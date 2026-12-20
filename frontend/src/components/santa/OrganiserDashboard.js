"use client";

import { useState } from "react";
import { ArrowLeft, Bell, CalendarDays, Copy, Gift, Settings, Shuffle, Users, Eye, Trash2 } from "lucide-react";
import Card from "@/components/ui/Card";
import Button from "@/components/ui/Button";
import Badge from "@/components/ui/Badge";
import Modal from "@/components/ui/Modal";
import Field from "@/components/workspace/Field";
import { celebrate } from "@/lib/celebrate";
import { drawNames, giftStatuses, inr, newParticipant, stageOf } from "@/lib/santa-store";

const tabs = [
  ["overview", "Overview", Eye], ["people", "Participants", Users], ["draw", "Draw names", Shuffle],
  ["gifts", "Gift progress", Gift], ["schedule", "Event schedule", CalendarDays], ["reminders", "Send reminders", Bell],
  ["settings", "Event settings", Settings],
];

export function inviteLink(event) {
  return (typeof window === "undefined" ? "" : window.location.origin) + "/dashboard/santa?code=" + event.code;
}

export default function OrganiserDashboard({ event, save, onBack, onDelete, onOpenAs }) {
  const [tab, setTab] = useState("overview");
  const [confirm, setConfirm] = useState(null);
  const [copied, setCopied] = useState("");
  const [message, setMessage] = useState("");
  const [person, setPerson] = useState({ name: "", email: "" });
  const [note, setNote] = useState("");
  const drawn = ["drawn", "revealed", "completed"].includes(event.status);
  const joined = event.participants.filter((p) => p.joined).length;
  const nameOf = (id) => event.participants.find((p) => p.id === id)?.name ?? "?";
  const update = (patch) => save({ ...event, ...patch });

  async function copy(label, text) {
    try { await navigator.clipboard.writeText(text); setCopied(label); } catch { setCopied("Copy failed. Select the text instead."); }
  }

  function runDraw() {
    const result = drawNames(event);
    setConfirm(null);
    if (result.error) { setMessage(result.error); return; }
    setMessage("");
    update({ assignments: result.assignments, previous: event.assignments, status: "drawn" });
    celebrate();
  }

  function removePerson(p) {
    const clear = drawn;
    update({
      participants: event.participants.filter((x) => x.id !== p.id),
      rules: { ...event.rules, exclusions: event.rules.exclusions.filter((x) => !x.includes(p.id)) },
      ...(clear && { assignments: {}, previous: event.assignments, status: "open" }),
    });
    setConfirm(null);
  }

  return (
    <div className="jm-santa">
      <Button variant="text" onClick={onBack}><ArrowLeft aria-hidden="true" /> All Secret Santa events</Button>
      <div className="jm-santa-head">
        <div><h1 className="jm-santa-title">{event.name}</h1>
          <p className="jm-muted">{event.type} · {event.theme} · {inr(event.budgetMin)} to {inr(event.budgetMax)}</p></div>
        <Badge tone={drawn ? "pine" : "gold"}>{stageOf(event)}</Badge>
      </div>
      <p className="jm-data-notice">Demo mode: events are saved in this browser only. Connecting the Events API will make them shared across devices.</p>

      <div className="jm-santa-tabs" role="tablist" aria-label="Organiser dashboard">
        {tabs.map(([id, label, Icon]) => (
          <button key={id} role="tab" aria-selected={tab === id} onClick={() => setTab(id)}><Icon size={16} aria-hidden="true" />{label}</button>
        ))}
      </div>

      <Card className="jm-santa-panel" role="tabpanel">
        {tab === "overview" && <div className="grid gap-4">
          <div className="jm-santa-stats">
            <div><b>{event.participants.length}</b><span>Participants</span></div>
            <div><b>{joined}</b><span>Joined</span></div>
            <div><b>{drawn ? "Yes" : "No"}</b><span>Names drawn</span></div>
            <div><b>{event.dates.exchange || "-"}</b><span>Gift exchange</span></div>
          </div>
          <div className="jm-santa-invite">
            <div><small>Invitation code</small><b>{event.code}</b></div>
            <div className="min-w-0"><small>Invitation link</small><code>{inviteLink(event)}</code></div>
            <Button onClick={() => copy("Link copied", inviteLink(event))}><Copy aria-hidden="true" /> Copy link</Button>
            <Button onClick={() => copy("Code copied", event.code)}>Copy code</Button>
          </div>
          {copied && <p role="status" className="jm-muted text-sm">{copied}</p>}
          <p className="jm-muted text-sm">Assignments are private. Not even the organiser can see who is gifting to whom until the reveal.</p>
          {event.announcements.length > 0 && <div><h2 className="jm-santa-sub">Announcements</h2>
            <ul className="jm-santa-people">{event.announcements.map((a) => <li key={a.id}><span>{a.text}<small>{new Date(a.at).toLocaleString("en-IN")}</small></span></li>)}</ul></div>}
        </div>}

        {tab === "people" && <div className="grid gap-4">
          {(event.status === "open" || event.rules.allowLate || event.status === "draft") ? (
            <form className="jm-santa-row" onSubmit={(e) => { e.preventDefault(); if (!person.name.trim() || event.participants.length >= event.limit) return;
              update({ participants: [...event.participants, newParticipant(person.name, person.email)] }); setPerson({ name: "", email: "" }); }}>
              <Field label="Name" value={person.name} onChange={(e) => setPerson({ ...person, name: e.target.value })} />
              <Field type="email" label="Email (optional)" value={person.email} onChange={(e) => setPerson({ ...person, email: e.target.value })} />
              <Button type="submit" variant="primary" disabled={event.participants.length >= event.limit}>Add</Button>
            </form>) : <p className="jm-muted text-sm">Registration is closed and names are drawn. Removing someone clears the draw so you can redraw.</p>}
          <ul className="jm-santa-people">
            {event.participants.map((p) => <li key={p.id}>
              <span>{p.name}<small>{p.email || "No email"}</small></span>
              <Badge tone={p.joined ? "pine" : "gold"}>{p.joined ? "Joined" : "Invited"}</Badge>
              <button type="button" aria-label={"Remove " + p.name} onClick={() => (drawn ? setConfirm({ kind: "remove", p }) : removePerson(p))}><Trash2 size={16} /></button>
            </li>)}
          </ul>
          {event.participants.length === 0 && <p className="jm-muted">No participants yet. Share the invitation link or add people above.</p>}
        </div>}

        {tab === "draw" && <div className="grid gap-4">
          <h2 className="jm-santa-sub">Draw names</h2>
          <p className="jm-muted text-sm">Run the draw only after registration closes and the list is final. It affects everyone, so you will be asked to confirm.</p>
          {message && <p role="alert" className="jm-santa-error">{message}</p>}
          {event.status === "open" && <div><Button variant="primary" onClick={() => setConfirm({ kind: "draw" })}><Shuffle aria-hidden="true" /> Draw names</Button></div>}
          {event.status === "drawn" && <>
            <p><Badge tone="pine">Names drawn</Badge> Assignments are locked and private.</p>
            <div className="jm-santa-actions"><Button onClick={() => setConfirm({ kind: "redraw" })}>Redraw</Button></div>
            <h2 className="jm-santa-sub">Gift exchange reveal</h2>
            <div className="jm-santa-row">
              <Field as="select" label="Reveal mode" value={event.revealMode} onChange={(e) => update({ revealMode: e.target.value })}>
                <option value="">Choose</option><option value="manual">Manual: participants guess their Santa</option><option value="digital">Digital: reveal on the website</option>
              </Field>
              <Button variant="primary" disabled={!event.revealMode} onClick={() => update({ status: "revealed" })}>Start reveal</Button>
            </div>
          </>}
          {event.status === "revealed" && <>
            <p><Badge tone="gold">Reveal in progress</Badge> Mode: {event.revealMode}.</p>
            {event.revealMode === "digital" && <ul className="jm-santa-people">{Object.entries(event.assignments).map(([g, r]) =>
              <li key={g}><span>{nameOf(g)} gifted to {nameOf(r)}</span></li>)}</ul>}
            <div><Button variant="primary" onClick={() => update({ status: "completed" })}>Mark event completed</Button></div>
          </>}
          {event.status === "completed" && <p><Badge tone="pine">Event completed</Badge> {event.thanks.length} thank-you message(s) sent. Great exchange!</p>}
        </div>}

        {tab === "gifts" && <div className="grid gap-3">
          <h2 className="jm-santa-sub">Gift progress</h2>
          {!drawn ? <p className="jm-muted">Progress appears after the draw.</p> : <>
            <ul className="jm-santa-people">{event.participants.map((p) => <li key={p.id}><span>{p.name}</span><Badge tone={["purchased", "wrapped", "delivered"].includes(p.giftStatus) ? "pine" : "gold"}>{giftStatuses[p.giftStatus]}</Badge></li>)}</ul>
            <div className="jm-progress" role="progressbar" aria-valuemin={0} aria-valuemax={event.participants.length}
              aria-valuenow={event.participants.filter((p) => ["purchased", "wrapped", "delivered"].includes(p.giftStatus)).length} aria-label="Gifts purchased">
              <span style={{ width: (event.participants.length ? event.participants.filter((p) => ["purchased", "wrapped", "delivered"].includes(p.giftStatus)).length / event.participants.length * 100 : 0) + "%" }} />
            </div></>}
        </div>}

        {tab === "schedule" && <div className="grid gap-3 sm:grid-cols-2">
          {[["open", "Registration opens"], ["close", "Registration closes"], ["reveal", "Assignment reveal"], ["exchange", "Gift exchange"]].map(([k, label]) =>
            <Field key={k} type="date" label={label} value={event.dates[k]} onChange={(e) => update({ dates: { ...event.dates, [k]: e.target.value } })} />)}
        </div>}

        {tab === "reminders" && <div className="grid gap-3">
          <h2 className="jm-santa-sub">Send reminders and announcements</h2>
          <div className="jm-santa-actions">
            {[["Registration closes on " + event.dates.close + ". Join before then!", "Registration deadline"],
              ["Gifts are due by " + event.dates.exchange + ". Budget: " + inr(event.budgetMin) + " to " + inr(event.budgetMax) + ".", "Gift deadline"]].map(([text, label]) =>
              <Button key={label} onClick={() => update({ announcements: [{ id: crypto.randomUUID(), text, at: new Date().toISOString() }, ...event.announcements] })}>{label}</Button>)}
          </div>
          <Field as="textarea" rows={3} label="Custom announcement" value={note} onChange={(e) => setNote(e.target.value)} />
          <div><Button variant="primary" disabled={!note.trim()} onClick={() => { update({ announcements: [{ id: crypto.randomUUID(), text: note.trim(), at: new Date().toISOString() }, ...event.announcements] }); setNote(""); }}>Post announcement</Button></div>
          <p className="jm-muted text-sm">Announcements show in each participant&apos;s notifications. Email and push delivery need the backend.</p>
        </div>}

        {tab === "settings" && <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Event name" value={event.name} onChange={(e) => update({ name: e.target.value })} />
          <Field label="Gift theme" value={event.giftTheme} onChange={(e) => update({ giftTheme: e.target.value })} />
          <Field type="number" min="0" label="Minimum budget (INR)" value={event.budgetMin} onChange={(e) => update({ budgetMin: Number(e.target.value) })} />
          <Field type="number" min="0" label="Maximum budget (INR)" value={event.budgetMax} onChange={(e) => update({ budgetMax: Number(e.target.value) })} />
          <Field label="Restrictions" value={event.restrictions} onChange={(e) => update({ restrictions: e.target.value })} />
          <Field type="number" min="3" label="Participant limit" value={event.limit} onChange={(e) => update({ limit: Number(e.target.value) })} />
          <label className="jm-santa-check"><input type="checkbox" checked={event.rules.allowLate} onChange={(e) => update({ rules: { ...event.rules, allowLate: e.target.checked } })} />Allow late registration</label>
          <div className="sm:col-span-2"><Button onClick={() => setConfirm({ kind: "cancel" })}><Trash2 aria-hidden="true" /> Cancel event</Button></div>
        </div>}
      </Card>

      {drawn && <Card className="jm-santa-panel">
        <h2 className="jm-santa-sub">Open a participant dashboard</h2>
        <p className="jm-muted text-sm">Demo only. On a real deployment each person signs in on their own device.</p>
        <div className="jm-santa-actions">{event.participants.map((p) => <Button key={p.id} onClick={() => onOpenAs(p.id)}>{p.name}</Button>)}</div>
      </Card>}

      {confirm && <Modal title={{ draw: "Draw names?", redraw: "Redraw names?", cancel: "Cancel this event?", remove: "Remove and clear the draw?" }[confirm.kind]} onClose={() => setConfirm(null)}>
        <p className="my-3 jm-muted">{{
          draw: "This assigns a Secret Santa to all " + event.participants.length + " participants. Make sure the list is final.",
          redraw: "This replaces every assignment. Participants who already saw theirs will see a new one.",
          cancel: "The event and all its assignments will be deleted from this browser.",
          remove: "Removing " + confirm.p?.name + " clears every assignment. You will need to draw again.",
        }[confirm.kind]}</p>
        <div className="jm-santa-actions">
          <Button onClick={() => setConfirm(null)}>Keep as is</Button>
          <Button variant="primary" onClick={() => (confirm.kind === "cancel" ? onDelete() : confirm.kind === "remove" ? removePerson(confirm.p) : runDraw())}>Confirm</Button>
        </div>
      </Modal>}
    </div>
  );
}
