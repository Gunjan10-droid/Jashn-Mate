"use client";

import { useState } from "react";
import { festivalsForYear } from "../../../../backend/shared/calendar.mjs";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Field from "@/components/workspace/Field";
import { useEventAccess } from "@/hooks/useEvents";
import { useWorkspaceMutation, useWorkspaceQuery } from "@/hooks/useWorkspace";
import { workspaceRequest } from "@/services/workspace";
import { formatDate } from "@/lib/dashboard-dates";
import { themes } from "@/lib/themes";
import { EventAccessNotice, EventError } from "@/components/events/EventStates";
import AssistantAction from "@/components/workspace/AssistantAction";
import PlanVoice from "./PlanVoice";

const listFields = [["activities", "Activities and itinerary"], ["shopping", "Shopping requirements"],
  ["places", "Places to visit"], ["destinations", "Travel destinations"]];
const empty = { version: 0, attendanceTime: null, departureTime: null, attendanceStatus: "undecided", pickup: "", destination: "", notes: "", activities: [], shopping: [], places: [], destinations: [], budget: null, status: "draft" };

function FestivalEditor({ festival, year, initial, path, reload }) {
  const [draft, setDraft] = useState(() => ({
    ...empty, ...(initial ?? {}),
    ...Object.fromEntries(listFields.map(([key]) => [key, (initial?.[key] ?? []).join("\n")])),
  }));
  const [error, setError] = useState("");
  const saved = useWorkspaceMutation((body) => workspaceRequest(path, { method: "PUT", body }), [["festival-plan"], ["festivals"], ["gift-targets"], ["reminders"], ["notifications"]]);
  const update = (key, value) => setDraft((current) => ({ ...current, [key]: value }));

  function submit(event) {
    event.preventDefault();
    const lists = Object.fromEntries(listFields.map(([key]) => [key, draft[key].split("\n").map((line) => line.trim()).filter(Boolean)]));
    const tooLong = Object.entries(lists).some(([key, entries]) =>
      entries.length > (key === "destinations" ? 12 : 20) || entries.some((line) => line.length > (key === "destinations" ? 500 : 160)));
    if (tooLong) {
      setError("Use at most 20 short entries per list and 12 travel destinations.");
      return;
    }
    setError("");
    const body = { giftRequired: draft.giftRequired ?? false, version: draft.version, notes: draft.notes, status: draft.status, budget: draft.budget === "" ? null : draft.budget, ...lists };
    const travel = { attendanceTime: draft.attendanceTime, departureTime: draft.departureTime,
      attendanceStatus: draft.attendanceStatus, pickup: draft.pickup, destination: draft.destination };
    saved.mutate({ ...body, ...travel }, { onSuccess: (response) => update("version", response.plan.version) });
  }

  return <Card className="jm-panel">
    <div className="mb-4 grid gap-2">
      <div className="flex flex-wrap gap-2">
        <AssistantAction kind="festival" target={festival.id + ":" + year} />
        <Button href="/dashboard/reminders#reminder-preferences">Reminder preferences</Button>
        {(saved.data?.plan.giftRequired ?? initial?.giftRequired) && <Button
          href={"/dashboard/gifts?target=" + encodeURIComponent("FESTIVAL#" + year + "#" + festival.id)}>Continue to Gift Planning</Button>}
      </div>
      <PlanVoice onText={(text) => setDraft((current) => ({ ...current, notes: [current.notes, text].filter(Boolean).join("\n").slice(0, 3000) }))} />
    </div>
    <form onSubmit={submit} className="grid gap-3">
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Venue or destination" maxLength={500} value={draft.destination} onChange={(e) => update("destination", e.target.value)} />
        <Field label="Pickup or departure location" maxLength={500} value={draft.pickup} onChange={(e) => update("pickup", e.target.value)} />
        <Field type="time" label="Attendance time" value={draft.attendanceTime ?? ""} onChange={(e) => update("attendanceTime", e.target.value || null)} />
        <Field type="time" label="Planned departure" value={draft.departureTime ?? ""} onChange={(e) => update("departureTime", e.target.value || null)} />
        <Field as="select" label="Attendance status" value={draft.attendanceStatus} onChange={(e) => update("attendanceStatus", e.target.value)}>
          <option value="undecided">Undecided</option><option value="attending">Attending</option><option value="attended">Attended</option><option value="skipping">Skipping</option>
        </Field>
      </div>
      <Field as="textarea" label="Planning notes" rows={4} maxLength={3000} value={draft.notes} onChange={(e) => update("notes", e.target.value)} />
      <div className="grid gap-3 sm:grid-cols-2">
        {listFields.map(([key, label]) => <Field key={key} as="textarea" label={label + " (one per line)"} rows={3}
          maxLength={key === "destinations" ? 6000 : 3200} value={draft[key]} onChange={(e) => update(key, e.target.value)} />)}
        <Field label="Personal budget (INR)" type="number" min="0" max="10000000" step="0.01"
          value={draft.budget ?? ""} onChange={(e) => update("budget", e.target.value === "" ? null : Number(e.target.value))} />
        <Field as="select" label="Planning status" value={draft.status} onChange={(e) => update("status", e.target.value)}>
          <option value="draft">Draft</option><option value="planned">Planned</option><option value="completed">Completed</option>
        </Field>
      </div>
      <label className="flex gap-2"><input type="checkbox" checked={draft.giftRequired ?? false}
        onChange={(event) => update("giftRequired", event.target.checked)} />A gift is required</label>
      {error && <p className="jm-error" role="alert">{error}</p>}
      <EventError error={saved.error} reload={reload} />
      {saved.isSuccess && <p role="status">Plan saved.</p>}
      <div><Button type="submit" variant="primary" disabled={saved.isPending}>Save plan</Button></div>
    </form>
  </Card>;
}

export default function FestivalPlanPage({ festivalId, year }) {
  const access = useEventAccess();
  const festival = festivalsForYear(Number(year)).find(({ id }) => id === festivalId);
  const path = festival ? "/festivals/" + encodeURIComponent(festivalId) + "/plan?year=" + year : null;
  const plan = useWorkspaceQuery(["festival-plan", festivalId, year], path);
  const [revision, setRevision] = useState(0);

  return <div className="grid gap-5">
    <div><Button href="/dashboard/planner?view=festivals">Seasonal Celebrations</Button></div>
    {!festival ? <h1 className="text-2xl font-semibold">Festival date unavailable</h1> : <>
      <div className="border-s-4 ps-3" style={{ borderInlineStartColor: themes[festival.theme]?.accent }}>
        <h1 className="text-2xl font-semibold">{festival.name}</h1><p className="jm-muted">{formatDate(festival.date)}</p>
      </div>
      {!access.ready ? <EventAccessNotice {...access} /> : plan.isLoading ? <p role="status">Loading festival plan…</p>
        : plan.isError ? <EventError error={plan.error} reload={() => plan.refetch()} />
        : plan.isSuccess && <FestivalEditor key={revision} festival={festival} year={year} initial={plan.data.plan} path={path}
          reload={async () => { await plan.refetch(); setRevision((value) => value + 1); }} />}
    </>}
  </div>;
}
