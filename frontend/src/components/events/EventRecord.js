"use client";

import { useState } from "react";
import Button from "@/components/ui/Button";
import { useEvent, useEventAccess } from "@/hooks/useEvents";
import EventDetails from "./EventDetails";
import EventPlan from "./EventPlan";
import { EventAccessNotice, EventError } from "./EventStates";

export default function EventRecord({ eventId, planning = false }) {
  const access = useEventAccess();
  const [reloadKey, setReloadKey] = useState(0);
  const event = useEvent(eventId);
  const back = planning ? "/dashboard/planner" : "/dashboard/events";
  const Editor = planning ? EventPlan : EventDetails;

  return (
    <div className="grid gap-5">
      <div><Button href={back}>{planning ? "All plans" : "All events"}</Button></div>
      <h1 className="text-2xl font-semibold">{event.data?.name ?? (planning ? "Event plan" : "Event details")}</h1>
      {!access.ready ? <EventAccessNotice {...access} />
        : event.isLoading ? <p role="status">Loading event…</p>
        : event.isError ? <EventError error={event.error} reload={() => event.refetch()} />
        : event.data && <Editor key={event.data.id + ":" + reloadKey} event={event.data} reload={async () => {
          await event.refetch();
          setReloadKey((key) => key + 1);
        }} />}
    </div>
  );
}
