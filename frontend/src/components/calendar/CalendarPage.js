"use client";

import { useMemo, useState } from "react";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";
import { eventConflicts, festivalsForYear, verifiedYears } from "../../../../backend/shared/calendar.mjs";
import { useEventAccess, useEvents } from "@/hooks/useEvents";
import { formatDate, formatTimestamp, localDateKey } from "@/lib/dashboard-dates";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Modal from "@/components/ui/Modal";
import { EventAccessNotice, EventError } from "@/components/events/EventStates";

const CalendarGrid = dynamic(() => import("./CalendarGrid"), {
  ssr: false, loading: () => <p role="status">Loading calendar…</p>,
});

export default function CalendarPage() {
  const router = useRouter();
  const access = useEventAccess();
  const query = useEvents();
  const [range, setRange] = useState(null);
  const [entry, setEntry] = useState(null);

  const entries = useMemo(() => {
    if (!range) return [];
    const visible = (value) => value >= range.start && value < range.end;
    const fromYear = Number(range.start.slice(0, 4));
    const toYear = Number(range.end.slice(0, 4));
    const holidays = [...festivalsForYear(fromYear), ...(toYear !== fromYear ? festivalsForYear(toYear) : [])];
    const events = query.data ?? [];
    const conflicts = new Set(eventConflicts(events).flat());
    return [
      ...holidays.filter(({ date }) => visible(date)).map((holiday) => ({
        id: holiday.id + ":" + holiday.date, date: holiday.date, title: holiday.name, allDay: true,
        color: "#256d57", url: "#event", extendedProps: { holiday },
      })),
      ...events.filter((event) => event.status !== "cancelled" && visible(localDateKey(new Date(event.startsAt))))
        .map((event) => ({
          id: event.id, title: event.name + " · " + event.category, start: event.startsAt,
          end: event.endsAt || undefined, color: conflicts.has(event.id) ? "#9a3527" : "#334155",
          url: "#event", extendedProps: { event, conflict: conflicts.has(event.id) },
        })),
    ];
  }, [query.data, range]);
  const personal = entries.filter(({ allDay }) => !allDay);
  const festivals = entries.filter(({ allDay }) => allDay);
  const event = entry?.event;

  function selectDate(date) {
    const day = localDateKey(date);
    const existing = entries.filter((item) => (item.date || localDateKey(new Date(item.start))) === day);
    if (existing.length) setEntry({ day, existing });
    else router.push("/dashboard/events/create?date=" + day);
  }

  return (
    <div className="grid gap-5">
      <h1 className="text-2xl font-semibold">Calendar</h1>
      {!access.ready && <EventAccessNotice {...access} />}
      {query.isError && <EventError error={query.error} reload={() => query.refetch()} />}
      {query.isLoading && <p role="status">Loading your events…</p>}
      <Card className="jm-panel">
        <h2 className="mb-3 text-lg font-semibold" aria-live="polite">{range?.title ?? "Schedule"}</h2>
        <p className="jm-muted mb-3">Green: festivals. Slate: personal events. Red: overlapping events. Times use your browser’s time zone.</p>
        <CalendarGrid entries={entries} onDate={selectDate} onEntry={setEntry}
          onRange={(start, end, title) => setRange({ start: localDateKey(start), end: localDateKey(end), title })} />
      </Card>
      <Card className="jm-panel">
        <h2 className="mb-2 font-semibold">In this view</h2>
        {range && !verifiedYears.includes(Number(range.start.slice(0, 4))) && <p className="jm-muted">Movable festival dates are published here for 2026 and 2027.</p>}
        {access.ready && query.isSuccess && !personal.length && <p className="jm-muted">No personal events in this view.</p>}
        <ul className="divide-y divide-[var(--jm-line)]">
          {[
            ...festivals.map(({ extendedProps: item }) => [item.holiday.date, item.holiday.name, item]),
            ...personal.map(({ extendedProps: item }) => [localDateKey(new Date(item.event.startsAt)), item.event.name, item]),
          ].sort(([a], [b]) => a.localeCompare(b)).map(([day, title, item]) => (
            <li key={day + (item.event?.id || item.holiday.id)} className="flex flex-wrap items-center justify-between gap-2 py-2">
              <span>{formatDate(day)} · {title}{item.event && " · " + formatTimestamp(item.event.startsAt)}
                {item.conflict && " · Time conflict"}</span>
              <Button onClick={() => setEntry(item)}>Open</Button>
            </li>
          ))}
        </ul>
      </Card>
      {entry && <Modal title={event?.name ?? entry.holiday?.name ?? formatDate(entry.day)} onClose={() => setEntry(null)}>
        {event && <>
          <p className="my-3">{event.category} · {formatTimestamp(event.startsAt)}{entry.conflict && " · Time conflict"}</p>
          <div className="flex flex-wrap gap-2">
            <Button href={"/dashboard/events/" + event.id}>Event details</Button>
            <Button href={"/dashboard/planner/" + event.id}>Open plan</Button>
          </div>
        </>}
        {entry.holiday && <Button className="mt-3" href={"/dashboard/planner/festivals/" + entry.holiday.id + "/" + entry.holiday.date.slice(0, 4)}>Plan this festival</Button>}
        {entry.existing && <div className="grid gap-2">
          {entry.existing.map((item) => <Button key={item.id} onClick={() => setEntry(item.extendedProps)}>{item.title}</Button>)}
          <Button href={"/dashboard/events/create?date=" + entry.day}>Create another event</Button>
        </div>}
      </Modal>}
    </div>
  );
}
