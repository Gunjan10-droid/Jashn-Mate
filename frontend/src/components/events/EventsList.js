"use client";

import { useState } from "react";
import { CalendarDays, Plus } from "lucide-react";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import EmptyState from "@/components/ui/EmptyState";
import { useEventAccess, useEvents } from "@/hooks/useEvents";
import { formatDate } from "@/lib/dashboard-dates";
import { EventAccessNotice, EventError } from "./EventStates";

export default function EventsList({ planning = false }) {
  const access = useEventAccess();
  const events = useEvents();
  const [search, setSearch] = useState("");
  const [{ filter, asOf }, setFilter] = useState({ filter: "all" });
  const [order, setOrder] = useState("ascending");
  const list = (events.data ?? []).filter((event) => {
    const matches = [event.name, event.category, event.hostName, event.venue, event.address]
      .some((field) => field?.toLowerCase().includes(search.trim().toLowerCase()));
    if (!matches) return false;
    if (filter === "upcoming") return event.status === "planned" && event.startsAt >= asOf;
    return filter === "all" || event.status === filter;
  });
  if (order === "descending") list.reverse();

  return (
    <div className="grid gap-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">{planning ? "Event planning" : "My events"}</h1>
        <Button variant="primary" href="/dashboard/events/create"><Plus aria-hidden="true" /> Create event</Button>
      </div>
      {!access.ready ? <EventAccessNotice {...access} /> : (
        <Card className="jm-panel">
          <div className="mb-4 grid gap-3 text-sm sm:grid-cols-[minmax(0,1fr)_auto_auto]">
            <label>Search events
              <input type="search" value={search} onChange={(event) => setSearch(event.target.value)}
                className="mt-1 block min-h-11 w-full rounded-md border border-[var(--jm-line)] px-3" />
            </label>
            <label>Filter
              <select value={filter} onChange={(event) => {
                const filter = event.target.value;
                setFilter({ filter, asOf: filter === "upcoming" ? new Date().toISOString() : undefined });
              }}
                className="mt-1 block min-h-11 w-full rounded-md border border-[var(--jm-line)] px-2">
                <option value="all">All events</option><option value="upcoming">Upcoming</option>
                <option value="completed">Completed</option><option value="cancelled">Cancelled</option>
              </select>
            </label>
            <label>Order
              <select value={order} onChange={(event) => setOrder(event.target.value)}
                className="mt-1 block min-h-11 w-full rounded-md border border-[var(--jm-line)] px-2">
                <option value="ascending">Oldest first</option><option value="descending">Newest first</option>
              </select>
            </label>
          </div>
          {events.isLoading ? <p role="status">Loading events…</p>
            : events.isError ? <EventError error={events.error} reload={() => events.refetch()} />
            : list.length ? (
              <ul className="divide-y divide-[var(--jm-line)]">
                {list.map((event) => (
                  <li key={event.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                    <div className="min-w-0">
                      <h2 className="font-semibold">{event.name}</h2>
                      <p className="jm-muted">{event.category} · {formatDate(event.date)} · {event.startTime} · {event.status}</p>
                      {event.venue && <p className="jm-muted">{event.venue}</p>}
                    </div>
                    <Button href={(planning ? "/dashboard/planner/" : "/dashboard/events/") + event.id}
                      aria-label={(planning ? "Plan " : "Open ") + event.name}>{planning ? "Open plan" : "Open event"}</Button>
                  </li>
                ))}
              </ul>
            ) : <EmptyState icon={CalendarDays} title="No matching events">
              {events.data?.length ? "Change the filter or search terms." : "Create an event to get started."}
            </EmptyState>}
        </Card>
      )}
    </div>
  );
}
