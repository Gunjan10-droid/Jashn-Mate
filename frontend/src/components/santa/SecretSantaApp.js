"use client";

import { useState, useSyncExternalStore } from "react";
import { ArrowLeft, Gift, PartyPopper, Users } from "lucide-react";
import Card from "@/components/ui/Card";
import Button from "@/components/ui/Button";
import Badge from "@/components/ui/Badge";
import Field from "@/components/workspace/Field";
import CreateEvent from "./CreateEvent";
import OrganiserDashboard from "./OrganiserDashboard";
import ParticipantDashboard from "./ParticipantDashboard";
import { celebrate } from "@/lib/celebrate";
import { inr, newParticipant, stageOf, useSantaEvents } from "@/lib/santa-store";
import "./santa.css";

const today = () => new Date().toISOString().slice(0, 10);

function JoinFlow({ events, save, initialCode, onBack, onJoined }) {
  const [code, setCode] = useState(initialCode);
  const [event, setEvent] = useState(null);
  const [step, setStep] = useState(0);
  const [who, setWho] = useState({ name: "", email: "" });
  const [error, setError] = useState("");
  const [personId, setPersonId] = useState(null);

  function find(e) {
    e?.preventDefault();
    const found = events.find((x) => x.code === code.trim().toUpperCase() && x.status !== "draft");
    if (!found) { setError("No open event matches that code. Check it with your organiser."); return; }
    setError(""); setEvent(found); setStep(1);
  }

  const closedReason = event && (event.status !== "open" ? "Registration is closed because names are already drawn."
    : event.dates.close && event.dates.close < today() && !event.rules.allowLate ? "Registration closed on " + event.dates.close + "." : "");

  function verify(e) {
    e.preventDefault();
    const email = who.email.trim().toLowerCase();
    if (!who.name.trim() || !/^\S+@\S+\.\S+$/.test(email)) { setError("Enter your name and a valid email."); return; }
    const invited = event.participants.find((p) => p.email === email);
    if (invited?.joined) { setPersonId(invited.id); setError(""); setStep(4); return; }
    if (closedReason) { setError(closedReason); return; }
    if (!invited && event.participants.length >= event.limit) { setError("This event is full."); return; }
    setError(""); setStep(3);
  }

  function join() {
    const email = who.email.trim().toLowerCase();
    const invited = event.participants.find((p) => p.email === email);
    const person = invited ?? newParticipant(who.name, email);
    const next = { ...person, name: who.name.trim() || person.name, joined: true };
    const updated = { ...event, participants: invited ? event.participants.map((p) => (p.id === person.id ? next : p)) : [...event.participants, next] };
    save(updated); setEvent(updated); setPersonId(person.id); setStep(4);
  }

  const live = event && events.find((x) => x.id === event.id);
  const me = live?.participants.find((p) => p.id === personId);

  return (
    <div className="jm-santa">
      <Button variant="text" onClick={onBack}><ArrowLeft aria-hidden="true" /> Back</Button>
      <h1 className="jm-santa-title">Join Secret Santa</h1>
      <Card className="jm-santa-panel">
        {step === 0 && <form className="grid gap-3" onSubmit={find}>
          <Field label="Invitation code" value={code} maxLength={6} placeholder="K7M2QX" onChange={(e) => setCode(e.target.value.toUpperCase())} />
          <p className="jm-muted text-sm">Enter the code, or open the invitation link your organiser sent. QR scanning is not available yet.</p>
          <div><Button type="submit" variant="primary" disabled={code.trim().length < 4}>Find event</Button></div>
        </form>}

        {step === 1 && event && <div className="grid gap-3">
          <h2 className="jm-santa-sub">{event.name}</h2>
          <dl className="jm-santa-review">
            <div><dt>Organiser</dt><dd>{event.organiser || "Event organiser"}</dd></div>
            <div><dt>Gift budget</dt><dd>{inr(event.budgetMin)} to {inr(event.budgetMax)}</dd></div>
            <div><dt>Deadlines</dt><dd>Register by {event.dates.close}, reveal {event.dates.reveal}, exchange {event.dates.exchange}</dd></div>
            <div><dt>Rules</dt><dd>{event.giftKind} gifts · {event.delivery}{event.restrictions && " · " + event.restrictions}</dd></div>
          </dl>
          {closedReason && <p role="alert" className="jm-santa-error">{closedReason}</p>}
          <div><Button variant="primary" onClick={() => setStep(2)}>Continue</Button></div>
        </div>}

        {step === 2 && <form className="grid gap-3" onSubmit={verify}>
          <h2 className="jm-santa-sub">Verify your invitation</h2>
          <p className="jm-muted text-sm">Use the email your organiser invited. Demo mode checks it against the guest list; real sign-in comes with Cognito.</p>
          <Field label="Your name" value={who.name} onChange={(e) => setWho({ ...who, name: e.target.value })} />
          <Field type="email" label="Email" value={who.email} onChange={(e) => setWho({ ...who, email: e.target.value })} />
          <div><Button type="submit" variant="primary">Verify</Button></div>
        </form>}

        {step === 3 && <div className="grid gap-3">
          <h2 className="jm-santa-sub">Join {event.name}?</h2>
          <p className="jm-muted">You are joining as {who.name} ({who.email}).</p>
          <div><Button variant="primary" onClick={join}><PartyPopper aria-hidden="true" /> Join event</Button></div>
        </div>}

        {step === 4 && me && <div className="grid gap-3">
          <h2 className="jm-santa-sub">You&apos;re in, {me.name}!</h2>
          <p className="jm-muted">Next: add your wishlist so your Santa knows what you like, then wait for the draw.</p>
          <div><Button variant="primary" onClick={() => onJoined(live.id, personId)}>Go to my dashboard</Button></div>
        </div>}
        {error && <p role="alert" className="jm-santa-error">{error}</p>}
      </Card>
    </div>
  );
}

export default function SecretSantaApp() {
  const { events, save, remove } = useSantaEvents();
  const [view, setView] = useState({ name: "home" });
  const [prefill, setPrefill] = useState("");
  const [dismissed, setDismissed] = useState(false);
  const urlCode = useSyncExternalStore(() => () => {}, () => new URLSearchParams(window.location.search).get("code") ?? "", () => "");

  const current = events.find((e) => e.id === view.eventId);
  const home = () => { setDismissed(true); setView({ name: "home" }); };
  if (urlCode && !dismissed && view.name === "home") return <JoinFlow events={events} save={save} initialCode={urlCode.toUpperCase()} onBack={home}
    onJoined={(eventId, personId) => { setDismissed(true); setView({ name: "me", eventId, personId }); }} />;

  if (view.name === "create") return <CreateEvent onCancel={home} onPublish={(event) => { save(event); celebrate(); setView({ name: "org", eventId: event.id }); }} />;
  if (view.name === "join") return <JoinFlow events={events} save={save} initialCode={prefill} onBack={home}
    onJoined={(eventId, personId) => setView({ name: "me", eventId, personId })} />;
  if (view.name === "org" && current) return <OrganiserDashboard event={current} save={save} onBack={home}
    onDelete={() => { remove(current.id); home(); }} onOpenAs={(personId) => setView({ name: "me", eventId: current.id, personId, from: "org" })} />;
  if (view.name === "me" && current) return <ParticipantDashboard event={current} personId={view.personId} save={save}
    onBack={() => (view.from === "org" ? setView({ name: "org", eventId: current.id }) : home())}
    onSwitch={(personId) => setView({ ...view, personId })} />;

  return (
    <div className="jm-santa">
      <section className="jm-santa-hero">
        <h1 className="jm-santa-title">Secret Santa</h1>
        <p>Welcome! Make your gift exchange memorable.</p>
      </section>
      <div className="jm-santa-choices">
        <button type="button" onClick={() => setView({ name: "create" })} className="jm-santa-choice" data-tone="red">
          <Gift aria-hidden="true" /><b>Create Secret Santa</b><span>For organisers</span></button>
        <button type="button" onClick={() => { setPrefill(""); setView({ name: "join" }); }} className="jm-santa-choice" data-tone="green">
          <Users aria-hidden="true" /><b>Join Secret Santa</b><span>For participants</span></button>
      </div>
      <p className="jm-data-notice">Demo mode: events are saved in this browser only, until the Events API is connected.</p>
      {events.length > 0 && <div className="grid gap-3">
        <h2 className="jm-santa-sub">Your events</h2>
        <ul className="jm-santa-people">{events.map((e) => <li key={e.id}>
          <span>{e.name}<small>{e.participants.length} participants · code {e.code}</small></span>
          <Badge tone={e.status === "open" ? "gold" : "pine"}>{stageOf(e)}</Badge>
          <Button onClick={() => setView({ name: "org", eventId: e.id })}>Manage</Button>
        </li>)}</ul>
      </div>}
    </div>
  );
}
