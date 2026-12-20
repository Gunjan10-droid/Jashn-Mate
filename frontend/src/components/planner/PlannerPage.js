"use client";

import { useState, useSyncExternalStore } from "react";
import { eventConflicts, festivalsForYear, groupByDate, verifiedYears } from "../../../../backend/shared/calendar.mjs";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import { useEventAccess, useEvents } from "@/hooks/useEvents";
import { useWorkspaceQuery } from "@/hooks/useWorkspace";
import { formatDate } from "@/lib/dashboard-dates";
import { EventAccessNotice, EventError } from "@/components/events/EventStates";

function subscribeToYear(callback) {
  window.addEventListener("focus", callback);
  return () => window.removeEventListener("focus", callback);
}

function getCurrentYear() {
  return new Date().getUTCFullYear();
}

export default function PlannerPage({ initialTab, created }) {
  const access = useEventAccess();
  const events = useEvents();
  const [tab, setTab] = useState(initialTab === "events" ? "events" : "festivals");
  const currentYear = useSyncExternalStore(subscribeToYear, getCurrentYear, () => null);
  const [selectedYear, setYear] = useState(null);
  const year = selectedYear ?? currentYear;
  const catalog = useWorkspaceQuery(["festivals", year], year === null ? null : "/festivals?year=" + year, {
    enabled: tab === "festivals",
  });
  const conflicts = new Set(eventConflicts(events.data ?? []).flat());

  return <div className="grid gap-5">
    <h1 className="text-2xl font-semibold">Event Planning and Management</h1>
    <div className="flex flex-wrap gap-2" aria-label="Planning views">
      <Button aria-pressed={tab === "festivals"} variant={tab === "festivals" ? "primary" : "secondary"} onClick={() => setTab("festivals")}>Seasonal Celebrations</Button>
      <Button aria-pressed={tab === "events"} variant={tab === "events" ? "primary" : "secondary"} onClick={() => setTab("events")}>My Events{events.data ? " (" + events.data.length + ")" : ""}</Button>
    </div>
    {tab === "festivals" && year === null && <p role="status">Loading festival dates…</p>}
    {tab === "festivals" && year !== null && <Card className="jm-panel">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Button disabled={year <= 1900} onClick={() => setYear(year - 1)} aria-label="Previous year">Previous</Button>
        <h2 className="font-semibold">{year}</h2>
        <Button disabled={year >= 2100} onClick={() => setYear(year + 1)} aria-label="Next year">Next</Button>
      </div>
      {!verifiedYears.includes(year) && <p className="jm-muted">Movable festival dates have not been verified for {year}.</p>}
      <EventError error={catalog.error} reload={() => catalog.refetch()} />
      <ul className="divide-y divide-[var(--jm-line)]">
        {(catalog.data?.festivals ?? festivalsForYear(year)).map((festival) => <li key={festival.id}
          className="flex flex-wrap items-center justify-between gap-2 py-2">
          <div><strong>{festival.name}</strong><p className="jm-muted">{formatDate(festival.date)}</p></div>
          <Button href={"/dashboard/planner/festivals/" + festival.id + "/" + year}>Open plan</Button>
        </li>)}
      </ul>
    </Card>}
    {tab === "events" && <>
      {!access.ready ? <EventAccessNotice {...access} /> : <>
        {events.isLoading && <p role="status">Loading events…</p>}
        <EventError error={events.error} reload={() => events.refetch()} />
        {events.isSuccess && !events.data.length && <p>No events to plan yet.</p>}
        {groupByDate(events.data ?? []).map(([date, items]) => <Card key={date} className="jm-panel">
          <h2 className="font-semibold">{formatDate(date)} · {items.filter(({ status }) => status !== "cancelled").length} scheduled</h2>
          <ul className="divide-y divide-[var(--jm-line)]">
            {items.map((event) => <li key={event.id} id={"event-" + event.id}
              className={"flex scroll-mt-24 flex-wrap items-center justify-between gap-2 py-2" + (event.id === created ? " rounded-md bg-primary/10 px-3" : "")}>
              <div><strong>{event.name}</strong>{event.id === created && <p role="status">Event created</p>}<p className="jm-muted">{event.startTime} · {event.category} · {event.status}{conflicts.has(event.id) && " · Time conflict"}</p></div>
              <Button href={"/dashboard/planner/" + event.id}>Open plan</Button>
            </li>)}
          </ul>
        </Card>)}
      </>}
    </>}
  </div>;
}
