"use client";

import { useState } from "react";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Field from "@/components/workspace/Field";
import { EventError, EventAccessNotice } from "@/components/events/EventStates";
import { useDashboardSession } from "@/components/layout/DashboardSession";
import { useEventAccess } from "@/hooks/useEvents";
import { useWorkspaceMutation, useWorkspaceQuery } from "@/hooks/useWorkspace";
import { workspaceRequest } from "@/services/workspace";

const flags = {
  weeklySummary: "Show a weekly summary of upcoming events",
  dayBefore: "Remind me the day before new events",
  eventDay: "Remind me on the day of new events",
  giftReminders: "Enable gift reminders for new gift requirements",
  departureReminders: "Enable departure reminders for new travel plans",
  browserAlerts: "Enable browser alerts while the dashboard is open",
};

function Preferences({ initial }) {
  const [draft, setDraft] = useState(initial);
  const mutation = useWorkspaceMutation((body) => workspaceRequest("/me/preferences", {
    method: "PATCH", body,
  }), [["preferences"], ["dashboard"]]);
  const update = (key, value) => setDraft((current) => ({ ...current, [key]: value }));

  function save(event) {
    event.preventDefault();
    const { version, ...preferences } = draft;
    mutation.mutate({ version, preferences }, { onSuccess: setDraft });
  }

  return <form className="grid gap-4" onSubmit={save}>
    <Field label="Display name" maxLength={120} value={draft.displayName} onChange={(event) => update("displayName", event.target.value)} />
    <Field label="Default pickup city or address" maxLength={160} value={draft.city} onChange={(event) => update("city", event.target.value)} />
    <Field label="Default time zone (IANA)" required value={draft.timeZone} onChange={(event) => update("timeZone", event.target.value)} />
    <Field label="Minutes before departure" type="number" min="1" max="180" required value={draft.departureMinutes}
      onChange={(event) => update("departureMinutes", Number(event.target.value))} />
    {Object.entries(flags).map(([key, label]) => <label key={key} className="flex items-center gap-2">
      <input type="checkbox" checked={draft[key]} onChange={async (event) => {
        const checked = event.target.checked;
        if (key === "browserAlerts" && checked && typeof Notification !== "undefined" && Notification.permission === "default") {
          await Notification.requestPermission();
        }
        update(key, checked);
      }} />{label}
    </label>)}
    <p className="jm-muted">To use your current location, allow location access in your browser when Journey Planner asks. You can also enter an address.</p>
    <p className="jm-muted">Email is configured per reminder when verified delivery is available.</p>
    <div><Button type="submit" variant="primary" disabled={mutation.isPending}>Save settings</Button></div>
    <EventError error={mutation.error} />
    {mutation.isSuccess && <p role="status">Settings saved.</p>}
  </form>;
}

export default function SettingsPage() {
  const access = useEventAccess();
  const { user, signOut } = useDashboardSession();
  const query = useWorkspaceQuery(["preferences"], access.connected ? "/me" : null);
  return <div className="grid gap-5">
    <h1 className="text-2xl font-semibold">Settings</h1>
    <Card className="jm-panel">
      <p>{user?.email}</p>
      <Button onClick={signOut}>Sign out</Button>
    </Card>
    {!access.connected || !access.ready ? <EventAccessNotice {...access} /> : <Card className="jm-panel">
      {query.isLoading && <p role="status">Loading settings…</p>}
      <EventError error={query.error} reload={() => query.refetch()} />
      {query.data && <Preferences initial={query.data} />}
    </Card>}
  </div>;
}
