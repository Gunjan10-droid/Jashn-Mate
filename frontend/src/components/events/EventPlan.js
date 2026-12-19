"use client";

import { useState } from "react";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import { emptyPlan, planFields } from "@/lib/event-schema.mjs";
import { useEventMutation, useEvents } from "@/hooks/useEvents";
import Field from "@/components/workspace/Field";
import AssistantAction from "@/components/workspace/AssistantAction";
import { editPlan } from "@/services/events.service";
import { EventError } from "./EventStates";

const control = "mt-1 block min-h-11 w-full rounded-md border border-[var(--jm-line)] px-3 py-2";

export default function EventPlan({ event, reload }) {
  const initial = event.plan ?? emptyPlan;
  const { data: events = [] } = useEvents();
  const sameDay = events.filter((item) => item.date === event.date && item.id !== event.id && item.status !== "cancelled");
  const conflicting = sameDay.filter((item) => event.status !== "cancelled" && event.endsAt && item.endsAt
    && item.startsAt < event.endsAt && event.startsAt < item.endsAt);
  const [travel, setTravel] = useState(() => ({
    pickup: initial.pickup ?? "", destination: initial.destination ?? "", travelMode: initial.travelMode ?? "Car",
    budget: initial.budget ?? null, bufferMinutes: initial.bufferMinutes ?? 15,
    attendanceStatus: initial.attendanceStatus ?? "undecided", completionStatus: initial.completionStatus ?? "pending",
  }));
  const update = (key, value) => setTravel((current) => ({ ...current, [key]: value }));
  const [attendanceTime, setAttendanceTime] = useState(initial.attendanceTime ?? "");
  const [activities, setActivities] = useState(initial.activities.join("\n"));
  const [notes, setNotes] = useState(initial.notes);
  const [checklist, setChecklist] = useState(initial.checklist);
  const [gift, setGift] = useState(event.giftRequired);
  const [validation, setValidation] = useState("");
  const [saved, setSaved] = useState(false);
  const [version, setVersion] = useState(event.version);
  const mutation = useEventMutation((plan) => editPlan(event.id, {
    version, plan, giftRequired: gift,
  }));

  function submit(submission) {
    submission.preventDefault();
    const parsed = planFields.safeParse({
      attendanceTime: attendanceTime || null,
      activities: activities.split("\n").map((line) => line.trim()).filter(Boolean),
      notes, checklist, ...travel,
    });
    if (!parsed.success) {
      setValidation("Use up to 20 activities and 30 checklist items. Give every checklist item a name.");
      return;
    }
    setValidation("");
    mutation.mutate(parsed.data, { onSuccess: (updated) => {
      setVersion(updated.version);
      setSaved(true);
    } });
  }

  const changeItem = (id, change) => setChecklist((items) =>
    items.map((item) => item.id === id ? { ...item, ...change } : item));

  return (
    <Card className="jm-panel">
      <h2 className="mb-2 text-lg font-semibold">Event information</h2>
      <p>{[event.category, event.hostName, event.relationship].filter(Boolean).join(" · ")}</p>
      <p>{event.date} · {event.startTime}{event.endTime && "–" + event.endTime} ({event.timeZone})</p>
      {(event.venue || event.address) && <p>{[event.venue, event.address].filter(Boolean).join(" · ")}</p>}
      {event.description && <p className="mt-2 whitespace-pre-wrap">{event.description}</p>}
      <p className="jm-muted mt-2">{sameDay.length} other events on this date{sameDay.length ? " · " + sameDay.map(({ name }) => name).join(", ") : ""}</p>
      {!!conflicting.length && <p className="jm-error mt-2">Time conflict with {conflicting.map(({ name }) => name).join(", ")}.</p>}
      <div className="my-3 flex flex-wrap gap-2">
        <Button href={"/dashboard/navigation/" + event.id}>Open navigation</Button>
        <AssistantAction kind="event" target={event.id} context={{
          name: event.name, date: event.date, timeZone: event.timeZone, startTime: event.startTime, endTime: event.endTime,
          category: event.category, venue: event.venue, giftRequired: event.giftRequired,
          sameDay: sameDay.map(({ id, name, startTime, endTime, plan }) => ({ id, name, startTime, endTime, attendanceTime: plan?.attendanceTime })),
        }} onApply={(suggestion) => {
          if (suggestion.attendanceTime !== undefined) setAttendanceTime(suggestion.attendanceTime ?? "");
          if (suggestion.notes !== undefined) setNotes(suggestion.notes);
          if (suggestion.activities) setActivities(suggestion.activities.join("\n"));
          if (suggestion.giftRequired !== undefined) setGift(suggestion.giftRequired);
          if (suggestion.destination !== undefined) update("destination", suggestion.destination);
        }} />
      </div>
      <h2 className="mb-4 text-lg font-semibold">Attendance and checklist</h2>
      <form onSubmit={submit} onChange={() => setSaved(false)}>
        <fieldset className="grid gap-4 text-sm" disabled={mutation.isPending}>
          <label>Attendance time ({event.timeZone})
            <input className={control} type="time" value={attendanceTime} onChange={(input) => setAttendanceTime(input.target.value)} />
          </label>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Pickup or departure location" maxLength={500} value={travel.pickup} onChange={(e) => update("pickup", e.target.value)} />
            <Field label="Destination (defaults to event venue)" maxLength={500} value={travel.destination} onChange={(e) => update("destination", e.target.value)} />
            <Field as="select" label="Travel mode" value={travel.travelMode} onChange={(e) => update("travelMode", e.target.value)}>
              <option value="Car">Car</option><option value="Pedestrian">Walk</option><option value="Scooter">Scooter</option><option value="Truck">Truck</option>
            </Field>
            <Field label="Travel buffer (minutes)" type="number" min="0" max="180" required value={travel.bufferMinutes}
              onChange={(e) => update("bufferMinutes", Number(e.target.value))} />
            <Field label="Estimated personal budget (INR)" type="number" min="0" max="10000000" step="0.01"
              value={travel.budget ?? ""} onChange={(e) => update("budget", e.target.value === "" ? null : Number(e.target.value))} />
            <Field as="select" label="Attendance status" value={travel.attendanceStatus} onChange={(e) => update("attendanceStatus", e.target.value)}>
              <option value="undecided">Undecided</option><option value="attending">Attending</option><option value="attended">Attended</option><option value="skipping">Skipping</option>
            </Field>
            <Field as="select" label="Completion status" value={travel.completionStatus} onChange={(e) => update("completionStatus", e.target.value)}>
              <option value="pending">Pending</option><option value="completed">Completed</option>
            </Field>
          </div>
          <label>Activities, one per line
            <textarea className={control} maxLength={2420} rows={3}
              value={activities} onChange={(input) => setActivities(input.target.value)} />
          </label>
          <label>Planning notes
            <textarea className={control} maxLength={3000} rows={4} value={notes} onChange={(input) => setNotes(input.target.value)} />
          </label>
          <label>Gift requirement
            <select className={control} value={gift === null ? "" : String(gift)}
              onChange={(input) => setGift(input.target.value === "" ? null : input.target.value === "true")}>
              <option value="">Unspecified</option><option value="true">Gift required</option><option value="false">No gift required</option>
            </select>
          </label>
          <fieldset className="grid gap-2">
            <legend className="mb-2 font-medium">Checklist</legend>
            {checklist.map((item, index) => (
              <div className="flex items-center gap-2" key={item.id}>
                <label className="grid min-h-11 min-w-11 place-items-center">
                  <input type="checkbox" checked={item.done} aria-label={"Complete item " + (index + 1)}
                    onChange={(input) => changeItem(item.id, { done: input.target.checked })} />
                </label>
                <input aria-label={"Checklist item " + (index + 1)} className={control + " min-w-0"} maxLength={160}
                  value={item.label} onChange={(input) => changeItem(item.id, { label: input.target.value })} />
                <Button onClick={() => setChecklist(checklist.filter(({ id }) => id !== item.id))}
                  aria-label={"Remove checklist item " + (index + 1)}>Remove</Button>
              </div>
            ))}
            <div><Button disabled={checklist.length >= 30} onClick={() => setChecklist([
              ...checklist, { id: crypto.randomUUID(), label: "", done: false },
            ])}>Add checklist item</Button></div>
          </fieldset>
          {validation && <p role="alert" className="jm-error">{validation}</p>}
          <EventError error={mutation.error} reload={reload} />
          {saved && <p role="status">Plan saved.</p>}
          <div><Button variant="primary" type="submit">{mutation.isPending ? "Saving…" : "Save plan"}</Button></div>
        </fieldset>
      </form>
    </Card>
  );
}
