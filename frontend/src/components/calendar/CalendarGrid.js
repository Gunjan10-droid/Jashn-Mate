"use client";

import { useEffect, useEffectEvent, useRef } from "react";
import { Calendar } from "@fullcalendar/core";
import dayGrid from "@fullcalendar/daygrid";
import timeGrid from "@fullcalendar/timegrid";
import interaction from "@fullcalendar/interaction";

const controls = [
  ["Previous", "prev"], ["Today", "today"], ["Next", "next"],
  ["Month", "dayGridMonth"], ["Week", "timeGridWeek"], ["Day", "timeGridDay"],
];

export default function CalendarGrid({ entries, onRange, onDate, onEntry }) {
  const element = useRef(null);
  const calendar = useRef(null);
  const handleRange = useEffectEvent(onRange);
  const handleDate = useEffectEvent(onDate);
  const handleEntry = useEffectEvent(onEntry);

  useEffect(() => {
    const instance = new Calendar(element.current, {
      plugins: [dayGrid, timeGrid, interaction],
      initialView: "dayGridMonth",
      headerToolbar: false,
      height: "auto",
      dayMaxEvents: true,
      nowIndicator: true,
      eventTimeFormat: { hour: "numeric", minute: "2-digit", meridiem: "short" },
      datesSet: ({ start, end, view }) => handleRange(start, end, view.title, view.type),
      dateClick: ({ date }) => handleDate(date),
      eventClick: ({ event, jsEvent }) => {
        jsEvent.preventDefault();
        handleEntry(event.extendedProps);
      },
    });
    calendar.current = instance;
    instance.render();
    return () => {
      instance.destroy();
      calendar.current = null;
    };
  }, []);

  useEffect(() => {
    const source = calendar.current?.addEventSource(entries);
    return () => source?.remove();
  }, [entries]);

  function navigate(action) {
    const instance = calendar.current;
    if (action === "prev" || action === "next" || action === "today") instance?.[action]();
    else instance?.changeView(action);
  }

  return (
    <>
      <div className="mb-3 flex flex-wrap gap-2" aria-label="Calendar controls">
        {controls.map(([label, action]) => (
          <button key={label} className="jm-button jm-button--secondary" type="button" onClick={() => navigate(action)}>{label}</button>
        ))}
      </div>
      <div className="overflow-x-auto"><div className="min-w-[34rem] sm:min-w-0" ref={element} /></div>
    </>
  );
}
