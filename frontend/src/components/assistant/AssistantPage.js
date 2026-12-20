"use client";

import { useRef, useState } from "react";
import { useEventAccess, useEvents } from "@/hooks/useEvents";
import { useWorkspaceMutation, useWorkspaceQuery } from "@/hooks/useWorkspace";
import { workspaceRequest } from "@/services/workspace";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Field from "@/components/workspace/Field";
import PlanVoice from "@/components/planner/PlanVoice";
import { EventAccessNotice, EventError } from "@/components/events/EventStates";

function text(value) {
  return typeof value === "string" ? value : "";
}

function PlanFields({ value }) {
  return <ul className="list-disc space-y-1 pl-5">
    {Object.entries(value).filter(([key]) => key !== "version").map(([key, item]) =>
      <li key={key}><span className="font-medium">{key.replace(/[A-Z]/g, (letter) => " " + letter.toLowerCase())}</span>{" "}
        {item && typeof item === "object" && !Array.isArray(item) ? <PlanFields value={item} />
          : Array.isArray(item) ? item.map((entry) => typeof entry === "string" ? entry : entry.label).join(", ")
            : String(item ?? "Unspecified")}</li>)}
  </ul>;
}

export default function AssistantPage({ initial }) {
  const access = useEventAccess();
  const events = useEvents();
  const [kind, setKind] = useState(["festival", "gift"].includes(initial.kind) ? initial.kind : "event");
  const [eventId, setEventId] = useState(text(initial.eventId));
  const [giftId, setGiftId] = useState(text(initial.giftId));
  const [year, setYear] = useState(text(initial.year));
  const [festivalGift, setFestivalGift] = useState(initial.kind === "gift" && Boolean(initial.festivalId));
  const [festivalId, setFestivalId] = useState(text(initial.festivalId));
  const [sessionId, setSessionId] = useState(text(initial.session));
  const [message, setMessage] = useState("");
  const [mode, setMode] = useState("chat");
  const [voice, setVoice] = useState(false);
  const [saved, setSaved] = useState({});
  const attempt = useRef(null);
  const festivalPath = year && (kind === "festival" || (kind === "gift" && festivalGift)) ? "/festivals?year=" + encodeURIComponent(year) : null;
  const catalog = useWorkspaceQuery(["festivals", year], festivalPath);
  const sessions = useWorkspaceQuery(["assistant-session", sessionId], sessionId ? "/assistant/sessions/" + sessionId : null,
    { enabled: access.connected, retry: false });
  const turns = useWorkspaceMutation((body) => workspaceRequest("/assistant/turns", {
    method: "POST", body, timeoutMs: 28_000,
  }), [["assistant-session"]]);
  const confirm = useWorkspaceMutation((id) => workspaceRequest("/assistant/drafts/" + id + "/confirm", {
    method: "POST", body: { confirm: true },
  }), [["events"], ["dashboard"], ["gifts"], ["festival-plan"], ["reminders"], ["notifications"]]);

  function clearConversation() {
    setSessionId("");
    setSaved({});
    attempt.current = null;
    turns.reset();
  }

  function submit(event) {
    event.preventDefault();
    if (turns.isPending || !message.trim()) return;
    const target = kind === "festival" || (kind === "gift" && festivalGift) ? { kind, festivalId, year: Number(year), ...(giftId && kind === "gift" && { giftId }) }
      : { kind, eventId, ...(kind === "gift" && giftId && { giftId }) };
    const signature = JSON.stringify({ message, mode, target });
    if (attempt.current?.signature !== signature) attempt.current = {
      signature, id: crypto.randomUUID(), sessionId: sessionId || crypto.randomUUID(),
    };
    const { id, sessionId: idOfSession } = attempt.current;
    turns.mutate({ id, sessionId: idOfSession, message, target, mode }, {
      onSuccess: () => { setSessionId(idOfSession); setMessage(""); attempt.current = null; },
    });
  }

  const history = sessions.data?.history ?? (turns.data ? [turns.data] : []);
  return <div className="grid gap-5">
    <h1 className="text-2xl font-semibold">AI Assistant</h1>
    {!access.connected || !access.ready ? <EventAccessNotice {...access} /> : <Card className="jm-panel">
      <form className="grid gap-3" onSubmit={submit}>
        <fieldset className="grid gap-3" disabled={turns.isPending || confirm.isPending}>
          <Field as="select" label="Planning context" value={kind} onChange={(event) => {
            setKind(event.target.value); setGiftId(""); clearConversation();
          }}>
            <option value="event">Personal event</option>
            <option value="festival">Festival &amp; holiday celebration</option>
            <option value="gift">Gift</option>
          </Field>
          {kind === "gift" && <label className="flex gap-2"><input type="checkbox" checked={festivalGift}
            onChange={(event) => { setFestivalGift(event.target.checked); setGiftId(""); clearConversation(); }} />Gift for a festival</label>}
          {kind === "festival" || (kind === "gift" && festivalGift) ? <>
            <Field label="Festival year" type="number" min="1900" max="2100" required value={year}
              onChange={(event) => { setYear(event.target.value); setFestivalId(""); clearConversation(); }} />
            <Field as="select" label="Celebration" required value={festivalId}
              onChange={(event) => { setFestivalId(event.target.value); clearConversation(); }}>
              <option value="">Select a celebration</option>
              {(catalog.data?.festivals ?? []).map((festival) =>
                <option value={festival.id} key={festival.id}>{festival.name} · {festival.date}</option>)}
            </Field>
            <EventError error={catalog.error} reload={() => catalog.refetch()} />
          </> : <Field as="select" label="Event" required value={eventId} onChange={(event) => {
            setEventId(event.target.value); setGiftId(""); clearConversation();
          }}>
            <option value="">Select an event</option>
            {(events.data ?? []).filter((event) => kind !== "gift" || event.giftRequired).map((event) =>
              <option key={event.id} value={event.id}>{event.name} · {event.date}</option>)}
          </Field>}
          <Field as="select" label="Action" value={mode} onChange={(event) => setMode(event.target.value)}>
            <option value="chat">Discuss this plan</option>
            <option value="research">Research a public question</option>
            <option value="draft">Prepare a plan for review</option>
          </Field>
          {mode === "research" && <p className="jm-muted">Enter a public search question. Avoid including private names or addresses.</p>}
          <Field as="textarea" label="Message" required rows={4} maxLength={3000}
            value={message} onChange={(event) => setMessage(event.target.value)} />
          <div className="flex flex-wrap gap-2">
            <Button type="submit" variant="primary">Send</Button>
            <Button onClick={() => setVoice(!voice)} aria-expanded={voice}>Voice input</Button>
            {sessionId && <Button onClick={clearConversation}>New conversation</Button>}
          </div>
        </fieldset>
      </form>
      {voice && <PlanVoice onText={setMessage} />}
      {turns.isPending && <p role="status">Working on your request…</p>}
      <EventError error={turns.error ?? confirm.error ?? sessions.error} />
      <ol className="grid gap-4">
        {history.map((entry) => <li key={entry.id} className="grid gap-2 border-t pt-3">
          <p className="font-semibold">{entry.question}</p>
          <p className="whitespace-pre-wrap">{entry.text}</p>
          {entry.mode === "research" && !(entry.sources?.length) && <p className="jm-muted">
            This response did not include separate source metadata. Check the provider references before relying on current facts.
          </p>}
          {entry.sources?.length > 0 && <ul aria-label="Research sources">
            {entry.sources.map((source) => <li key={source.url}>
              <a className="underline" href={source.url} target="_blank" rel="noreferrer">{source.title}</a>
            </li>)}
          </ul>}
          {entry.draftId && <>
            <PlanFields value={entry.changes} />
            <div><Button disabled={saved[entry.draftId] || confirm.isPending}
              onClick={() => confirm.mutate(entry.draftId, { onSuccess: () => setSaved((current) => ({ ...current, [entry.draftId]: true })) })}>
              {saved[entry.draftId] ? "Saved" : "Confirm and save"}
            </Button></div>
          </>}
        </li>)}
      </ol>
    </Card>}
  </div>;
}
