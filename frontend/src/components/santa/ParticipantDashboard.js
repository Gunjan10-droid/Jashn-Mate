"use client";

import { useState } from "react";
import { ArrowLeft, Bell, CalendarDays, Gift, Heart, MessageCircleQuestion, Sparkles } from "lucide-react";
import Card from "@/components/ui/Card";
import Button from "@/components/ui/Button";
import Badge from "@/components/ui/Badge";
import Field from "@/components/workspace/Field";
import { giftIdeas, giftStatuses, inr, stageOf } from "@/lib/santa-store";

const wishFields = [
  ["interests", "Hobbies and interests", "Photography, football, baking"], ["colours", "Favourite colours", "Green, gold"],
  ["categories", "Favourite categories", "Books, stationery, snacks"], ["dislikes", "Things you dislike", "Perfume, mugs"],
  ["links", "Gift ideas and product links", "Paste links, one per line"], ["notes", "Personal notes", "Anything your Santa should know"],
];

function WishlistForm({ wishlist, act }) {
  const [draft, setDraft] = useState(wishlist);
  return <form className="grid gap-3" onSubmit={(e) => { e.preventDefault(); act.mutate({ action: "updateMe", wishlist: draft }); }}>
    <h2 className="jm-santa-sub">My wishlist</h2>
    <p className="jm-muted text-sm">Only your assigned Secret Santa can see it.</p>
    {wishFields.map(([k, label, ph]) => <Field key={k} as={k === "links" || k === "notes" ? "textarea" : "input"} rows={k === "links" || k === "notes" ? 3 : undefined}
      maxLength={k === "links" || k === "notes" ? 600 : 300} label={label} placeholder={ph} value={draft[k] || ""} onChange={(e) => setDraft({ ...draft, [k]: e.target.value })} />)}
    <div><Button type="submit" variant="primary" disabled={act.isPending}>Save wishlist</Button></div>
    {act.isSuccess && <p className="jm-muted text-sm" role="status">Saved.</p>}
  </form>;
}

export default function ParticipantDashboard({ event, act, onBack, onOpenOrganiser }) {
  const personId = event.role.participantId;
  const me = event.participants.find((p) => p.id === personId);
  const [tab, setTab] = useState("home");
  const [question, setQuestion] = useState("");
  const [thanks, setThanks] = useState("");
  const [ideas, setIdeas] = useState(null);
  const drawn = ["drawn", "revealed", "completed"].includes(event.status);
  const recipient = drawn ? event.participants.find((p) => p.id === event.assignments[personId]) : null;
  const santa = event.participants.find((p) => event.assignments[p.id] === personId);
  const revealed = ["revealed", "completed"].includes(event.status) && event.revealMode === "digital";
  const asked = event.questions.filter((q) => q.fromId === personId);
  const received = event.questions.filter((q) => q.toId === personId);
  const patchMe = (patch) => act.mutate({ action: "updateMe", ...patch });

  if (!me) return null;

  const tabs = [["home", "My Secret Santa", Gift], ["wishlist", "My Wishlist", Heart], ["ideas", "AI Gift Ideas", Sparkles],
    ["ask", "Ask anonymously", MessageCircleQuestion], ["dates", "Dates", CalendarDays], ["notes", "Notifications", Bell]];

  return (
    <div className="jm-santa">
      <Button variant="text" onClick={onBack}><ArrowLeft aria-hidden="true" /> Back</Button>
      <div className="jm-santa-head">
        <div><h1 className="jm-santa-title">My Secret Santa</h1><p className="jm-muted">{event.name} · budget {inr(event.budgetMin)} to {inr(event.budgetMax)}</p></div>
        <Badge tone={drawn ? "pine" : "gold"}>{stageOf(event)}</Badge>
      </div>
      {onOpenOrganiser && <div><Button onClick={onOpenOrganiser}>Open organiser dashboard</Button></div>}

      <div className="jm-santa-tabs" role="tablist" aria-label="Participant dashboard">
        {tabs.map(([id, label, Icon]) => <button key={id} role="tab" aria-selected={tab === id} onClick={() => setTab(id)}><Icon size={16} aria-hidden="true" />{label}</button>)}
      </div>

      <Card className="jm-santa-panel" role="tabpanel">
        {act.error && <p role="alert" className="jm-santa-error">{act.error.message}</p>}
        {tab === "home" && <div className="grid gap-4">
          {!drawn ? <div className="jm-santa-wait"><b>Waiting for the draw</b><p className="jm-muted">The organiser will draw names after registration closes ({event.dates.close || "date not set"}). Fill in your wishlist while you wait.</p></div>
            : <div className="jm-santa-assign"><small>Assignment ready</small><b>You&apos;re gifting to {recipient?.name ?? "someone"}!</b><span>Only you can see this assignment.</span></div>}
          {drawn && <>
            <div>
              <h2 className="jm-santa-sub">My gift status</h2>
              <Field as="select" label="Status" disabled={act.isPending} value={me.giftStatus} onChange={(e) => patchMe({ giftStatus: e.target.value })}>
                {Object.entries(giftStatuses).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </Field>
            </div>
            {recipient && <div><h2 className="jm-santa-sub">{recipient.name}&apos;s wishlist</h2>
              <dl className="jm-santa-review">{wishFields.map(([k, label]) => recipient.wishlist[k] && <div key={k}><dt>{label}</dt><dd className="whitespace-pre-line">{recipient.wishlist[k]}</dd></div>)}</dl>
              {!Object.values(recipient.wishlist).some(Boolean) && <p className="jm-muted text-sm">They have not added a wishlist yet. Try asking a question anonymously.</p>}</div>}
          </>}
          {revealed && <div className="jm-santa-assign"><small>Reveal</small><b>Your Secret Santa was {santa?.name ?? "unknown"}!</b></div>}
          {revealed && <div className="grid gap-2">
            <Field as="textarea" rows={2} maxLength={500} label={"Thank-you message to " + (santa?.name ?? "your Santa")} value={thanks} onChange={(e) => setThanks(e.target.value)} />
            <div><Button variant="primary" disabled={!thanks.trim() || act.isPending} onClick={() => act.mutate({ action: "thank", text: thanks.trim() }, { onSuccess: () => setThanks("") })}>Send thank-you</Button></div>
            {event.thanks.filter((t) => t.to === personId).map((t) => <p key={t.id} className="jm-data-notice">Thank-you for your gift: {t.text}</p>)}
          </div>}
          {event.status === "revealed" && event.revealMode === "manual" && <p className="jm-data-notice">Manual reveal: guess your Santa at the gift exchange.</p>}
          {event.status === "completed" && <p className="jm-data-notice">Event complete. {event.thanksCount} thank-you message(s) were shared. Thanks for taking part!</p>}
        </div>}

        {tab === "wishlist" && <WishlistForm key={event.updatedAt} wishlist={me.wishlist} act={act} />}

        {tab === "ideas" && <div className="grid gap-3">
          <h2 className="jm-santa-sub">AI gift ideas</h2>
          {!recipient ? <p className="jm-muted">Ideas unlock after the draw, based on your recipient&apos;s wishlist and the budget.</p> : <>
            <div><Button variant="primary" onClick={() => setIdeas(giftIdeas(recipient, event))}><Sparkles aria-hidden="true" /> Get ideas for {recipient.name}</Button></div>
            <p className="jm-data-notice">Ideas are generated on this device from the wishlist and budget. Connecting the FestiSync agent will add richer, model-written suggestions.</p>
            {ideas && <div className="grid gap-4">
              {[["personal", "Personalised ideas"], ["diy", "DIY ideas"], ["budget", "Budget-friendly"], ["products", "Product searches"]].map(([k, label]) => ideas[k].length > 0 && (
                <div key={k}><h3 className="jm-santa-sub">{label}</h3>
                  <ul className="jm-santa-people">{ideas[k].map((g) => <li key={g.title}><span>{g.title}<small>{g.note}</small></span><Badge tone="gold">{inr(g.price)}</Badge>
                    <Button onClick={() => patchMe({ giftStatus: "planned" })}>Plan this</Button></li>)}</ul></div>))}
              <div><h3 className="jm-santa-sub">Gift message ideas</h3><ul className="jm-santa-people">{ideas.messages.map((m) => <li key={m}><span>{m}</span></li>)}</ul></div>
            </div>}
          </>}
        </div>}

        {tab === "ask" && <div className="grid gap-4">
          <h2 className="jm-santa-sub">Ask anonymously</h2>
          {recipient && <form className="grid gap-2" onSubmit={(e) => { e.preventDefault(); if (!question.trim()) return;
            act.mutate({ action: "ask", text: question.trim() }, { onSuccess: () => setQuestion("") }); }}>
            <Field label={"Question for " + recipient.name + " (they will not see who asked)"} value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={200} />
            <div><Button type="submit" variant="primary" disabled={!question.trim() || act.isPending}>Send question</Button></div>
          </form>}
          {!recipient && <p className="jm-muted">You can ask questions after the draw.</p>}
          {asked.length > 0 && <div><h3 className="jm-santa-sub">Your questions</h3>
            <ul className="jm-santa-people">{asked.map((q) => <li key={q.id}><span>{q.q}<small>{q.a ? "Answer: " + q.a : "Waiting for an answer"}</small></span></li>)}</ul></div>}
          {received.length > 0 && <div><h3 className="jm-santa-sub">Questions from your Secret Santa</h3>
            <ul className="jm-santa-people">{received.map((q) => <li key={q.id}><span>{q.q}
              <input aria-label={"Answer: " + q.q} className="mt-1 block min-h-11 w-full rounded-md border border-[var(--jm-line)] px-3 text-sm" defaultValue={q.a} placeholder="Type your answer, then leave the box" maxLength={300}
                onBlur={(e) => { if (e.target.value !== q.a) act.mutate({ action: "answer", questionId: q.id, text: e.target.value }); }} /></span></li>)}</ul></div>}
        </div>}

        {tab === "dates" && <div className="grid gap-2"><h2 className="jm-santa-sub">Important dates</h2>
          <dl className="jm-santa-review">
            {[["Registration opens", event.dates.open], ["Registration closes", event.dates.close], ["Assignment reveal", event.dates.reveal], ["Gift exchange", event.dates.exchange]].map(([l, d]) => <div key={l}><dt>{l}</dt><dd>{d || "Not set"}</dd></div>)}
            <div><dt>Rules</dt><dd>{inr(event.budgetMin)} to {inr(event.budgetMax)} · {event.giftKind} · {event.delivery}{event.restrictions && " · " + event.restrictions}</dd></div>
          </dl></div>}

        {tab === "notes" && <div className="grid gap-2"><h2 className="jm-santa-sub">Notifications</h2>
          {event.announcements.length === 0 ? <p className="jm-muted">No announcements yet.</p>
            : <ul className="jm-santa-people">{event.announcements.map((a) => <li key={a.id}><span>{a.text}<small>{new Date(a.at).toLocaleString("en-IN")}</small></span></li>)}</ul>}
        </div>}
      </Card>
    </div>
  );
}
