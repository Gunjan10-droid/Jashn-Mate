"use client";

import { useState } from "react";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import { eventFields } from "@/lib/event-schema.mjs";
import { EventError } from "./EventStates";

const inputStyle = "mt-1 block min-h-11 w-full rounded-md border border-[var(--jm-line)] bg-[var(--jm-paper)] px-3 py-2 text-sm";

const fields = [
  ["name", "Event name", "text", 160, true],
  ["category", "Category", "text", 80, true],
  ["hostName", "Host or related person", "text", 120],
  ["relationship", "Relationship", "text", 80],
  ["date", "Event date", "date", undefined, true],
  ["startTime", "Start time", "time", undefined, true],
  ["endTime", "End time", "time"],
  ["venue", "Venue", "text", 160],
  ["address", "Venue address", "text", 500],
  ["pickup", "Optional pickup point", "text", 500],
];

export default function EventForm({ draft, onChange, onSave, busy, disabled, error, reload, editing }) {
  const [validation, setValidation] = useState(null);

  function update(field, value) {
    setValidation(null);
    onChange({ ...draft, [field]: value });
  }

  function submit(event) {
    event.preventDefault();
    const timeZone = draft.timeZone || Intl.DateTimeFormat().resolvedOptions().timeZone;
    const parsed = eventFields.safeParse({ ...draft, timeZone, endTime: draft.endTime || null });
    if (!parsed.success) {
      const issue = parsed.error.issues[0];
      setValidation({ field: issue.path[0], message: issue.message });
      event.currentTarget.elements.namedItem(issue.path[0])?.focus();
      return;
    }
    setValidation(null);
    onSave(parsed.data);
  }

  return (
    <Card className="jm-panel">
      <h2 className="mb-4 text-lg font-semibold">{editing ? "Edit event details" : "Confirm event details"}</h2>
      <form className="grid gap-4" onSubmit={submit} noValidate>
        <fieldset className="grid gap-4 sm:grid-cols-2" disabled={busy}>
          {fields.map(([name, label, type, maxLength, required]) => (
            <label key={name} className="min-w-0 text-sm font-medium">
              {label}{required && " (required)"}
              <input className={inputStyle} name={name} type={type} maxLength={maxLength} required={required}
                value={draft[name] ?? ""} onChange={(event) => update(name, event.target.value)}
                aria-invalid={validation?.field === name || undefined}
                aria-describedby={validation?.field === name ? "event-validation" : undefined} />
            </label>
          ))}
          <label className="text-sm font-medium">Gift requirement
            <select className={inputStyle} value={draft.giftRequired === null ? "" : String(draft.giftRequired)}
              onChange={(event) => update("giftRequired", event.target.value === "" ? null : event.target.value === "true")}>
              <option value="">Unspecified</option>
              <option value="true">Gift required</option>
              <option value="false">No gift required</option>
            </select>
          </label>
          <label className="text-sm font-medium sm:col-span-2">Description or instructions
            <textarea className={inputStyle} rows={4} maxLength={3000} value={draft.description}
              onChange={(event) => update("description", event.target.value)} />
          </label>
        </fieldset>
        <p className="jm-muted">{draft.timeZone ? "Event time zone: " + draft.timeZone : "New events use your preferred time zone or your browser’s time zone."}</p>
        {validation && <p id="event-validation" role="alert" className="jm-error">{validation.message}</p>}
        <EventError error={error} reload={reload} />
        <div><Button variant="primary" type="submit" disabled={busy || disabled}>
          {busy ? "Saving…" : editing ? "Save changes" : "Save event"}
        </Button></div>
      </form>
    </Card>
  );
}
