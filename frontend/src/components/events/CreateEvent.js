"use client";

import { useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { z } from "zod";
import Button from "@/components/ui/Button";
import { emptyEvent } from "@/lib/event-schema.mjs";
import { useEventAccess, useEventMutation } from "@/hooks/useEvents";
import { useWorkspaceQuery } from "@/hooks/useWorkspace";
import { createEvent } from "@/services/events.service";
import EventForm from "./EventForm";
import InvitationInput from "./InvitationInput";

export default function CreateEvent({ initialDate }) {
  const router = useRouter();
  const access = useEventAccess();
  const preferences = useWorkspaceQuery(["preferences"], access.connected ? "/me" : null);
  const mutation = useEventMutation(createEvent);
  const [draft, setDraft] = useState(() => ({ ...emptyEvent, date: z.iso.date().safeParse(initialDate).success ? initialDate : "" }));
  const [sourceType, setSourceType] = useState("manual");
  const requestId = useRef(null);

  function save(event) {
    requestId.current ??= crypto.randomUUID();
    mutation.mutate({ event, sourceType, requestId: requestId.current }, {
      onSuccess: (saved) => router.push("/dashboard/planner?view=events&created=" + saved.id + "#event-" + saved.id),
    });
  }

  function apply(result, source) {
    setSourceType(source);
    setDraft((current) => ({
      ...current,
      ...Object.fromEntries(Object.keys(emptyEvent).filter((key) => result[key] !== null && result[key] !== undefined)
        .map((key) => [key, result[key]])),
    }));
  }

  return (
    <div className="grid gap-5">
      <div><Button href="/dashboard/events">All events</Button></div>
      <h1 className="text-2xl font-semibold">Create event</h1>
      <InvitationInput access={{ ...access, ready: access.ready && !access.local }} onApply={apply} />
      <EventForm draft={{ ...draft, timeZone: draft.timeZone || preferences.data?.timeZone || "" }} onChange={setDraft} onSave={save} busy={mutation.isPending}
        error={mutation.error} disabled={!access.ready} />
    </div>
  );
}
