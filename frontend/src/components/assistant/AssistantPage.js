"use client";

import { useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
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
  const [fresh, setFresh] = useState(false);
  const [activeSessionId, setActiveSessionId] = useState(text(initial.session));
  const [message, setMessage] = useState("");
  const [mode, setMode] = useState("chat");
  const [voice, setVoice] = useState(false);
  const client = useQueryClient();
  const attempt = useRef(null);
  const festivalPath = year && (kind === "festival" || (kind === "gift" && festivalGift)) ? "/festivals?year=" + encodeURIComponent(year) : null;
  const catalog = useWorkspaceQuery(["festivals", year], festivalPath);
  const isFestival = kind === "festival" || (kind === "gift" && festivalGift);
  const target = isFestival ? { kind, festivalId, year: Number(year), ...(kind === "gift" && giftId && { giftId }) }
    : { kind, eventId, ...(kind === "gift" && giftId && { giftId }) };
  const validTarget = isFestival ? Boolean(festivalId && Number(year) >= 1900 && Number(year) <= 2100) : Boolean(eventId);
  const targetKey = JSON.stringify(target);
  const queryKey = ["assistant-session", targetKey, activeSessionId];
  const sessionPath = activeSessionId ? "/assistant/sessions/" + encodeURIComponent(activeSessionId)
    : "/assistant/sessions/current?target=" + encodeURIComponent(targetKey);
  const sessions = useWorkspaceQuery(queryKey, validTarget && !fresh ? sessionPath : null,
    { enabled: access.connected, retry: false });
  const turns = useMutation({
    mutationFn: (body) => workspaceRequest("/assistant/turns", { method: "POST", body, timeoutMs: 29_000 }),
  });
  const confirm = useWorkspaceMutation((id) => workspaceRequest("/assistant/drafts/" + id + "/confirm", {
    method: "POST", body: { confirm: true },
  }), [["assistant-session"], ["events"], ["calendar"], ["festivals"], ["gifts"], ["gift-targets"], ["festival-plan"], ["reminders"], ["notifications"]]);

  function clearConversation(startFresh = false) {
    setActiveSessionId("");
    setFresh(startFresh);
    setMessage("");
    attempt.current = null;
    turns.reset();
    confirm.reset();
  }

  function submit(event) {
    event.preventDefault();
    if (turns.isPending || sessions.isLoading || sessions.isError || !validTarget || !message.trim()) return;
    const signature = JSON.stringify({ message, mode, target });
    if (attempt.current?.signature !== signature) attempt.current = {
      signature, id: crypto.randomUUID(), sessionId: sessions.data?.id || activeSessionId || crypto.randomUUID(),
    };
    const { id, sessionId } = attempt.current;
    turns.mutate({ id, sessionId, message, target, mode }, {
      onSuccess: (entry) => {
        const drafts = Object.fromEntries(Object.entries(sessions.data?.drafts ?? {}).map(([key, status]) =>
          [key, entry.draftId && status === "pending" ? "superseded" : status]));
        if (entry.draftId) drafts[entry.draftId] = "pending";
        client.setQueryData(["assistant-session", targetKey, sessionId], {
          ...sessions.data, id: sessionId, history: [...(sessions.data?.history ?? []).filter((turn) => turn.id !== entry.id), entry], drafts,
        });
        setActiveSessionId(sessionId);
        setFresh(false);
        setMessage("");
        attempt.current = null;
        client.invalidateQueries({ queryKey: ["assistant-session", targetKey] });
      },
    });
  }

  const history = fresh ? [] : sessions.data?.history ?? [];
  const savedHref = kind === "gift" ? "/dashboard/gifts?target=" + encodeURIComponent(isFestival ? "FESTIVAL#" + year + "#" + festivalId : eventId)
    : isFestival ? "/dashboard/planner/festivals/" + festivalId + "/" + year : "/dashboard/planner/" + eventId;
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
            <option value="chat">Plan or refine</option>
            <option value="research">Research a public question</option>
          </Field>
          {mode === "research" && <p className="jm-muted">Enter a public search question. Avoid including private names or addresses.</p>}
          <Field as="textarea" label="Message" required rows={4} maxLength={3000}
            value={message} onChange={(event) => setMessage(event.target.value)} />
          <div className="flex flex-wrap gap-2">
            <Button type="submit" variant="primary" disabled={!validTarget || sessions.isLoading || sessions.isError}>Send</Button>
            <Button onClick={() => setVoice(!voice)} aria-expanded={voice}>Voice input</Button>
            {sessions.data?.id && !fresh && <Button onClick={() => clearConversation(true)}>New conversation</Button>}
            {fresh && <Button onClick={() => clearConversation()}>Resume previous conversation</Button>}
          </div>
        </fieldset>
      </form>
      {voice && !turns.isPending && <PlanVoice onText={setMessage} />}
      {sessions.isLoading && <p role="status">Loading conversation…</p>}
      {turns.isPending && <p role="status">Working on your request…</p>}
      <EventError error={turns.error ?? confirm.error ?? sessions.error} reload={sessions.isError ? () => sessions.refetch() : undefined} />
      <ol className="grid gap-4">
        {history.map((entry) => <li key={entry.id} className="grid gap-2 border-t pt-3">
          <p className="font-semibold">{entry.question}</p>
          <p className="whitespace-pre-wrap">{entry.text}</p>
          {entry.researchUnavailable && <p className="jm-muted">Public search is unavailable. Recommendations are general guidance.</p>}
          {entry.researchText && <details>
            <summary className="cursor-pointer font-medium">Public research findings</summary>
            <p className="mt-2 whitespace-pre-wrap">{entry.researchText}</p>
          </details>}
          {entry.draftWarning && <p className="jm-muted">{entry.draftWarning}</p>}
          {entry.sources?.length > 0 && <ul aria-label="Research sources">
            {entry.sources.map((source) => <li key={source.url}>
              <a className="underline" href={source.url} target="_blank" rel="noreferrer">{source.title}</a>
            </li>)}
          </ul>}
          {entry.draftId && sessions.data?.drafts?.[entry.draftId] === "saved" && <div className="flex flex-wrap items-center gap-2">
            <p role="status">{kind === "gift" ? "Gift saved." : "Plan saved."}</p>
            <Button href={savedHref}>{kind === "gift" ? "View saved gifts" : "View saved plan"}</Button>
          </div>}
          {entry.draftId && sessions.data?.drafts?.[entry.draftId] === "pending" && <details className="rounded-md border border-[var(--jm-line)] p-3">
            <summary className="cursor-pointer font-medium">{kind === "gift" ? "Review gift proposal" : "Review proposed plan"}</summary>
            <PlanFields value={entry.changes} />
            <div className="mt-2"><Button variant="primary" disabled={confirm.isPending || turns.isPending}
              onClick={() => confirm.mutate(entry.draftId)}>
              {kind === "gift" ? "Confirm and save gift" : "Confirm and save plan"}
            </Button></div>
          </details>}
          {entry.draftId && sessions.data?.drafts?.[entry.draftId] === "superseded" && <p className="jm-muted">Revised in a later message.</p>}
        </li>)}
      </ol>
    </Card>}
  </div>;
}
