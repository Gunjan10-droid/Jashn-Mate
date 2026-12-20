"use client";

import { useEffect, useState, useSyncExternalStore } from "react";
import { useWorkspaceMutation, useWorkspaceQuery } from "@/hooks/useWorkspace";
import { useEventAccess } from "@/hooks/useEvents";
import { useDashboardUser } from "@/components/layout/DashboardSession";
import { workspaceRequest } from "@/services/workspace";
import { formatTimestamp } from "@/lib/dashboard-dates";
import Button from "@/components/ui/Button";
import { EventError } from "@/components/events/EventStates";

const prefix = "jashn-mate-browser-alerts:";
const change = "jashn-mate-alert-preference";

function subscribe(callback) {
  window.addEventListener(change, callback);
  window.addEventListener("storage", callback);
  return () => { window.removeEventListener(change, callback); window.removeEventListener("storage", callback); };
}

function getPreference(key) {
  try { return key ? Number(localStorage.getItem(key)) || 0 : 0; } catch { return 0; }
}

const deliveryLabels = {
  pending: "Email queued",
  sending: "Sending email",
  sent: "Email accepted by the delivery service",
  rejected: "Email rejected by the delivery service",
  "delivery-unconfirmed": "Email delivery unconfirmed",
};

function useBrowserPreference() {
  const user = useDashboardUser();
  const key = user ? prefix + (user.sub ?? user.email) : null;
  const enabledAt = useSyncExternalStore(subscribe, () => getPreference(key), () => 0);
  return { key, enabledAt };
}

export function BrowserAlerts() {
  const user = useDashboardUser();
  const settings = useWorkspaceQuery(["preferences"], user?.sub ? "/me" : null);
  const { enabledAt: deviceOptIn, key } = useBrowserPreference();
  const enabledAt = deviceOptIn || (settings.data?.browserAlerts ? 1 : 0);
  const notifications = useWorkspaceQuery(["notifications"], "/notifications", {
    enabled: Boolean(enabledAt), refetchInterval: enabledAt ? 30_000 : false,
  });
  useEffect(() => {
    if (!enabledAt || typeof Notification === "undefined" || Notification.permission !== "granted") return;
    const unread = (notifications.data ?? []).filter((notice) => !notice.read && Date.parse(notice.createdAt) >= enabledAt);
    const emittedKey = key + ":emitted";
    for (const notice of unread) {
      try {
        const emitted = JSON.parse(localStorage.getItem(emittedKey) ?? "[]");
        if (emitted.includes(notice.id)) continue;
        new Notification("Jashn-Mate", { body: notice.message, tag: notice.id });
        localStorage.setItem(emittedKey, JSON.stringify([...emitted, notice.id].slice(-100)));
      } catch {
        // In-app notifications remain available if this browser cannot show system alerts.
      }
    }
  }, [enabledAt, key, notifications.data]);
  return null;
}

export default function Notifications() {
  const access = useEventAccess();
  const { key, enabledAt } = useBrowserPreference();
  const [permission, setPermission] = useState("");
  const list = useWorkspaceQuery(["notifications"], "/notifications", { refetchInterval: 30_000 });
  const mark = useWorkspaceMutation((id) => workspaceRequest("/notifications/" + encodeURIComponent(id), {
    method: "PATCH", body: { read: true },
  }), [["notifications"]]);

  async function setAlerts() {
    if (enabledAt) {
      localStorage.removeItem(key);
    } else {
      if (typeof Notification === "undefined") { setPermission("This browser does not support system notifications."); return; }
      const result = await Notification.requestPermission();
      if (result !== "granted") { setPermission("Browser notifications are not allowed. In-app alerts remain available."); return; }
      localStorage.setItem(key, String(Date.now()));
    }
    setPermission("");
    window.dispatchEvent(new Event(change));
  }

  if (!access.ready) return <p className="jm-muted">Connect an account or enable the local workspace to view notifications.</p>;
  return <div className="grid gap-3">
    <div><Button onClick={() => setAlerts().catch(() => setPermission("Browser alerts are unavailable."))}>{enabledAt ? "Turn off browser alerts" : "Enable browser alerts"}</Button></div>
    <p className="jm-muted">Browser alerts require permission and an active dashboard. In-app notices are saved here.</p>
    {permission && <p role="status">{permission}</p>}
    {list.isLoading && <p role="status">Loading notifications…</p>}
    <EventError error={list.error ?? mark.error} reload={() => list.refetch()} />
    {list.isSuccess && !list.data.length && <p>No notifications yet.</p>}
    <ul className="divide-y divide-[var(--jm-line)]">
      {(list.data ?? []).map((notice) => <li key={notice.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
        <div><p className={!notice.read ? "font-semibold" : undefined}>{notice.message}</p>
          <p className="jm-muted">{formatTimestamp(notice.createdAt)}{deliveryLabels[notice.emailStatus] && " · " + deliveryLabels[notice.emailStatus]}</p></div>
        {!notice.read && <Button disabled={mark.isPending} onClick={() => mark.mutate(notice.id)}>Mark read</Button>}
      </li>)}
    </ul>
  </div>;
}
