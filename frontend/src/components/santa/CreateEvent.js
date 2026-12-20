"use client";

import { useState } from "react";
import { ArrowLeft, ArrowRight, Check, Plus, X } from "lucide-react";
import Card from "@/components/ui/Card";
import Button from "@/components/ui/Button";
import Field from "@/components/workspace/Field";
import { blankEvent, eventTypes, inr, newParticipant } from "@/lib/santa-store";

const steps = ["Event details", "Event dates", "Gift rules", "Participants", "Matching rules", "Preview"];

export default function CreateEvent({ onCancel, onPublish, busy = false, error: publishError = "" }) {
  const [event, setEvent] = useState(blankEvent);
  const [step, setStep] = useState(0);
  const [error, setError] = useState("");
  const [person, setPerson] = useState({ name: "", email: "" });
  const [pair, setPair] = useState({ a: "", b: "" });
  const [bulk, setBulk] = useState("");

  const set = (key, value) => setEvent((e) => ({ ...e, [key]: value }));
  const setIn = (group, key, value) => setEvent((e) => ({ ...e, [group]: { ...e[group], [key]: value } }));

  function validate() {
    if (step === 0 && !event.name.trim()) return "Give the event a name.";
    if (step === 1) {
      const { open, close, reveal, exchange } = event.dates;
      if (!open || !close || !reveal || !exchange) return "Fill in all four dates.";
      if (!(open <= close && close <= reveal && reveal <= exchange)) return "Dates must run in order: opening, closing, reveal, exchange.";
    }
    if (step === 2 && Number(event.budgetMin) > Number(event.budgetMax)) return "Minimum budget cannot be above the maximum.";
    if (step === 3 && !(Number(event.limit) >= 3 && Number(event.limit) <= 50)) return "Set a participant limit between 3 and 50.";
    if (step === 3 && event.participants.length > Number(event.limit)) return "You have more participants than the limit.";
    return "";
  }

  function next() {
    const message = validate();
    setError(message);
    if (!message) setStep((s) => Math.min(s + 1, steps.length - 1));
  }

  function addPerson(name, email) {
    if (!name.trim()) return false;
    if (event.participants.some((p) => p.email && p.email === email.trim().toLowerCase())) return false;
    setEvent((e) => ({ ...e, participants: [...e.participants, newParticipant(name, email)] }));
    return true;
  }

  function importList() {
    const rows = bulk.split("\n").map((r) => r.trim()).filter(Boolean);
    const seen = new Set(event.participants.map((p) => p.email).filter(Boolean));
    const added = [];
    for (const row of rows) {
      const [name, email = ""] = row.split(/[,;\t]/).map((x) => x.trim());
      const key = email.toLowerCase();
      if (!name || (key && seen.has(key))) continue;
      if (key) seen.add(key);
      added.push(newParticipant(name, email));
    }
    setEvent((e) => ({ ...e, participants: [...e.participants, ...added] }));
    setBulk("");
  }

  const nameOf = (id) => event.participants.find((p) => p.id === id)?.name ?? "?";

  return (
    <div className="jm-santa">
      <Button variant="text" onClick={onCancel}><ArrowLeft aria-hidden="true" /> Back</Button>
      <h1 className="jm-santa-title">Create Secret Santa</h1>
      <ol className="jm-santa-steps" aria-label="Progress">
        {steps.map((label, i) => (
          <li key={label} aria-current={i === step ? "step" : undefined} data-done={i < step}>
            <span>{i < step ? <Check aria-hidden="true" size={14} /> : i + 1}</span>{label}
          </li>
        ))}
      </ol>

      <Card className="jm-santa-panel">
        {step === 0 && <div className="grid gap-3">
          <Field label="Event name" maxLength={80} value={event.name} placeholder="College Secret Santa 2026"
            onChange={(e) => set("name", e.target.value)} />
          <Field as="select" label="Event type" value={event.type} onChange={(e) => set("type", e.target.value)}>
            {eventTypes.map((t) => <option key={t}>{t}</option>)}
          </Field>
          <Field as="textarea" rows={3} label="Description" maxLength={400} value={event.description}
            onChange={(e) => set("description", e.target.value)} />
          <Field as="select" label="Theme" value={event.theme} onChange={(e) => set("theme", e.target.value)}>
            {["Classic Christmas", "Winter Elegance", "Cosy Cabin", "Candy Cane", "Midnight Snow"].map((t) => <option key={t}>{t}</option>)}
          </Field>
        </div>}

        {step === 1 && <div className="grid gap-3 sm:grid-cols-2">
          <Field type="date" label="Registration opens" value={event.dates.open} onChange={(e) => setIn("dates", "open", e.target.value)} />
          <Field type="date" label="Registration closes" value={event.dates.close} onChange={(e) => setIn("dates", "close", e.target.value)} />
          <Field type="date" label="Assignment reveal" value={event.dates.reveal} onChange={(e) => setIn("dates", "reveal", e.target.value)} />
          <Field type="date" label="Gift exchange" value={event.dates.exchange} onChange={(e) => setIn("dates", "exchange", e.target.value)} />
          <Field as="select" label="Format" value={event.mode} onChange={(e) => set("mode", e.target.value)}>
            <option value="physical">Physical event</option><option value="virtual">Virtual event</option>
          </Field>
        </div>}

        {step === 2 && <div className="grid gap-3 sm:grid-cols-2">
          <Field type="number" min="0" label="Minimum budget (INR)" value={event.budgetMin} onChange={(e) => set("budgetMin", Number(e.target.value))} />
          <Field type="number" min="0" label="Maximum budget (INR)" value={event.budgetMax} onChange={(e) => set("budgetMax", Number(e.target.value))} />
          <Field label="Gift theme (optional)" value={event.giftTheme} onChange={(e) => set("giftTheme", e.target.value)} />
          <Field as="select" label="Gift type" value={event.giftKind} onChange={(e) => set("giftKind", e.target.value)}>
            <option value="either">Handmade or purchased</option><option value="handmade">Handmade only</option><option value="purchased">Purchased only</option>
          </Field>
          <Field as="select" label="Exchange method" value={event.delivery} onChange={(e) => set("delivery", e.target.value)}>
            <option value="in-person">In person</option><option value="shipping">Shipping</option>
          </Field>
          <Field label="Restrictions" value={event.restrictions} placeholder="No alcohol, no perishables"
            onChange={(e) => set("restrictions", e.target.value)} />
        </div>}

        {step === 3 && <div className="grid gap-4">
          <Field type="number" min="3" max="50" label="Participant limit" value={event.limit} onChange={(e) => set("limit", Number(e.target.value))} />
          <form className="jm-santa-row" onSubmit={(e) => { e.preventDefault(); if (addPerson(person.name, person.email)) setPerson({ name: "", email: "" }); }}>
            <Field label="Name" value={person.name} onChange={(e) => setPerson({ ...person, name: e.target.value })} />
            <Field type="email" label="Email (optional)" value={person.email} onChange={(e) => setPerson({ ...person, email: e.target.value })} />
            <Button type="submit" variant="primary"><Plus aria-hidden="true" /> Add</Button>
          </form>
          <Field as="textarea" rows={3} label="Import list (one per line: name, email)" value={bulk}
            placeholder={"Riya, riya@example.com\nArjun, arjun@example.com"} onChange={(e) => setBulk(e.target.value)} />
          <div><Button onClick={importList} disabled={!bulk.trim()}>Import list</Button></div>
          <p className="jm-muted text-sm">After you publish you also get an invitation link and code. Email invites are saved on the participant list. Sending them, and the QR code, need the backend and are not available yet.</p>
          <ul className="jm-santa-people">
            {event.participants.map((p) => <li key={p.id}>
              <span>{p.name}<small>{p.email}</small></span>
              <button type="button" aria-label={"Remove " + p.name}
                onClick={() => setEvent((e) => ({ ...e, participants: e.participants.filter((x) => x.id !== p.id),
                  rules: { ...e.rules, exclusions: e.rules.exclusions.filter((x) => !x.includes(p.id)) } }))}><X size={16} /></button>
            </li>)}
          </ul>
        </div>}

        {step === 4 && <div className="grid gap-3">
          {[["noSelf", "Do not assign a person to themselves"], ["avoidPrevious", "Avoid previous-year matches (applies when you redraw)"], ["allowLate", "Allow late registration"]].map(([key, label]) => (
            <label key={key} className="jm-santa-check"><input type="checkbox" checked={event.rules[key]} onChange={(e) => setIn("rules", key, e.target.checked)} />{label}</label>
          ))}
          <h2 className="jm-santa-sub">Exclusion pairs</h2>
          <p className="jm-muted text-sm">Two people in a pair will never be matched in either direction, for example partners.</p>
          {event.participants.length < 2 ? <p className="jm-muted text-sm">Add participants first to set exclusions.</p> : <>
            <div className="jm-santa-row">
              {["a", "b"].map((k) => <Field key={k} as="select" label={k === "a" ? "Person" : "Never matched with"} value={pair[k]}
                onChange={(e) => setPair({ ...pair, [k]: e.target.value })}>
                <option value="">Choose</option>
                {event.participants.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </Field>)}
              <Button disabled={!pair.a || !pair.b || pair.a === pair.b} onClick={() => { setIn("rules", "exclusions", [...event.rules.exclusions, [pair.a, pair.b]]); setPair({ a: "", b: "" }); }}>Add pair</Button>
            </div>
            <ul className="jm-santa-people">
              {event.rules.exclusions.map(([a, b], i) => <li key={i}><span>{nameOf(a)} and {nameOf(b)}</span>
                <button type="button" aria-label="Remove pair" onClick={() => setIn("rules", "exclusions", event.rules.exclusions.filter((_, j) => j !== i))}><X size={16} /></button></li>)}
            </ul>
          </>}
        </div>}

        {step === 5 && <div className="grid gap-3">
          <h2 className="jm-santa-sub">Review before publishing</h2>
          <dl className="jm-santa-review">
            <div><dt>Event</dt><dd>{event.name} · {event.type} · {event.theme}</dd></div>
            <div><dt>Dates</dt><dd>Opens {event.dates.open}, closes {event.dates.close}, reveal {event.dates.reveal}, exchange {event.dates.exchange} ({event.mode})</dd></div>
            <div><dt>Budget</dt><dd>{inr(event.budgetMin)} to {inr(event.budgetMax)} · {event.giftKind} · {event.delivery}{event.giftTheme && " · theme: " + event.giftTheme}</dd></div>
            <div><dt>Participants</dt><dd>{event.participants.length} of {event.limit}</dd></div>
            <div><dt>Matching</dt><dd>{event.rules.exclusions.length} exclusion pair(s){event.rules.allowLate ? ", late registration allowed" : ""}</dd></div>
          </dl>
        </div>}

        {(error || (step === steps.length - 1 && publishError)) && <p role="alert" className="jm-santa-error">{error || publishError}</p>}
        <div className="jm-santa-actions">
          <Button disabled={step === 0} onClick={() => { setError(""); setStep((s) => s - 1); }}><ArrowLeft aria-hidden="true" /> Back</Button>
          {step < steps.length - 1
            ? <Button variant="primary" onClick={next}>Next <ArrowRight aria-hidden="true" /></Button>
            : <Button variant="primary" disabled={busy} onClick={() => onPublish({ ...event, status: "open" })}>{busy ? "Publishing…" : "Publish event"}</Button>}
        </div>
      </Card>
    </div>
  );
}
