"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Modal from "@/components/ui/Modal";
import { emptyEvent } from "@/lib/event-schema.mjs";
import { editEvent, removeEvent } from "@/services/events.service";
import { useEventMutation } from "@/hooks/useEvents";
import EventForm from "./EventForm";
import { EventError } from "./EventStates";

const statuses = ["planned", "completed", "cancelled"];

export default function EventDetails({ event, reload }) {
  const router = useRouter();
  const [draft, setDraft] = useState(() => Object.fromEntries(
    Object.keys(emptyEvent).map((field) => [field, event[field] ?? emptyEvent[field]]),
  ));
  const [status, setStatus] = useState(event.status);
  const [version, setVersion] = useState(event.version);
  const [confirming, setConfirming] = useState(false);
  const details = useEventMutation((values) => editEvent(event.id, { ...values, version }));
  const deletion = useEventMutation(() => removeEvent(event.id, version));
  const busy = details.isPending || deletion.isPending;

  function save(values) {
    details.mutate(values, { onSuccess: (updated) => setVersion(updated.version) });
  }

  async function confirmDeletion() {
    try {
      await deletion.mutateAsync();
      router.replace("/dashboard/events");
    } catch {
      // The confirmation dialog displays the mutation error.
    }
  }

  return (
    <>
      <Card className="jm-panel grid gap-4">
        <form className="flex flex-wrap items-end gap-3" onSubmit={(submission) => {
          submission.preventDefault();
          if (status !== event.status) save({ status });
        }}>
          <label className="text-sm">Event status
            <select value={status} className="mt-1 block min-h-11 rounded-md border border-[var(--jm-line)] px-2"
              onChange={(change) => setStatus(change.target.value)}>
              {statuses.map((value) => <option key={value} value={value}>{value}</option>)}
            </select>
          </label>
          <Button type="submit" disabled={busy || status === event.status}>Save status</Button>
          <Button href={"/dashboard/planner/" + event.id}>Open plan</Button>
          <Button disabled={busy} onClick={() => setConfirming(true)}>Delete event</Button>
        </form>
        <p className="jm-muted">Source: {event.sourceType}</p>
      </Card>
      <EventForm editing draft={draft} onChange={setDraft} busy={busy} error={details.error} reload={reload}
        onSave={(value) => save({ event: value })} />
      {confirming && (
        <Modal title="Delete event?" onClose={() => { if (!deletion.isPending) setConfirming(false); }}>
          <p className="my-3">{event.name} and its plan will be removed.</p>
          <EventError error={deletion.error} reload={() => { setConfirming(false); reload(); }} />
          <div className="mt-4 flex flex-wrap gap-2">
            <Button disabled={deletion.isPending} onClick={() => setConfirming(false)}>Keep event</Button>
            <Button variant="primary" disabled={deletion.isPending} onClick={confirmDeletion}>
              {deletion.isPending ? "Deleting…" : "Delete event"}
            </Button>
          </div>
        </Modal>
      )}
    </>
  );
}
