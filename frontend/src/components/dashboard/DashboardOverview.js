"use client";

import { useSyncExternalStore } from "react";
import { useQuery } from "@tanstack/react-query";
import FadeIn from "@/components/animations/FadeIn";
import { useDashboardUser } from "@/components/layout/DashboardSession";
import ErrorState from "@/components/ui/ErrorState";
import useDashboard from "@/hooks/useDashboard";
import { getNextFestival, localDateKey, formatTimestamp } from "@/lib/dashboard-dates";
import { useEventAccess } from "@/hooks/useEvents";
import Card from "@/components/ui/Card";
import { listPlans } from "@/lib/festivalStore";
import Button from "@/components/ui/Button";
import EventActivity from "./EventActivity";
import FestivalCountdown from "./FestivalCountdown";
import GiftOverview from "./GiftOverview";
import StatsGrid from "./StatsGrid";
import UpcomingEvents from "./UpcomingEvents";
import WelcomeBanner from "./WelcomeBanner";

function subscribeToDate(callback) {
  let timer;
  function schedule() {
    clearTimeout(timer);
    const midnight = new Date();
    midnight.setHours(24, 0, 0, 0);
    timer = setTimeout(schedule, midnight.getTime() - Date.now() + 50);
    callback();
  }
  schedule();
  window.addEventListener("focus", schedule);
  return () => {
    clearTimeout(timer);
    window.removeEventListener("focus", schedule);
  };
}

function getToday() {
  return localDateKey(new Date());
}

async function getLocalActivity() {
  const plans = await listPlans();
  if (!Array.isArray(plans)) return [];

  return plans.flatMap((plan) => {
    if (typeof plan?.id !== "string" || typeof plan.festival !== "string"
      || !Number.isFinite(plan.createdAt) || Number.isNaN(new Date(plan.createdAt).getTime())) return [];
    return [{
      id: "local:" + plan.id,
      type: "plan.created",
      title: plan.festival,
      occurredAt: new Date(plan.createdAt).toISOString(),
      local: true,
    }];
  });
}

export default function DashboardOverview({ quickActions, workflow }) {
  const user = useDashboardUser();
  const today = useSyncExternalStore(subscribeToDate, getToday, () => null);
  const { connected, local: demo, apiConfigured, ready } = useEventAccess();
  const query = useDashboard();
  const local = useQuery({
    queryKey: ["dashboard-local-activity"],
    queryFn: getLocalActivity,
    enabled: Boolean(user) && !ready && !connected,
    refetchOnMount: "always",
    retry: false,
  });
  const data = query.isError ? null : query.data;
  const apiFestival = data?.nextFestival;
  const festival = today && apiFestival?.date >= today ? apiFestival : getNextFestival(today);
  const activity = [...(data?.recentActivity ?? []), ...(local.data ?? [])]
    .sort((a, b) => Date.parse(b.occurredAt) - Date.parse(a.occurredAt))
    .slice(0, 8);

  return (
    <div className="jm-dashboard">
      <WelcomeBanner name={user?.name?.trim()} festival={festival} />
      {demo && <p className="jm-data-notice">Development workspace · Data is saved in this browser.</p>}
      {!demo && !apiConfigured && <p className="jm-data-notice">The dashboard data service is awaiting configuration.</p>}
      {!demo && apiConfigured && !connected && (
        <p className="jm-data-notice">Connect your account to view your events. <Button href="/login/connect" variant="text">Connect account</Button></p>
      )}
      {query.isError && query.error.kind === "authentication" && <div><Button href="/login/connect">Sign in again</Button></div>}
      {query.isError && (
        <ErrorState error={query.error} onRetry={() => query.refetch()} retrying={query.isFetching} />
      )}
      {query.isLoading && <p role="status" className="jm-sr-only">Loading dashboard data</p>}
      <StatsGrid statistics={data?.statistics} loading={query.isLoading} />
      <FadeIn className="jm-dashboard-grid">
        <UpcomingEvents events={data?.upcomingEvents} loading={query.isLoading} linked={ready} />
        <div className="jm-panel-stack">
          <FestivalCountdown festival={festival} today={today} />
          <GiftOverview gifts={data?.gifts} loading={query.isLoading} />
        </div>
        <EventActivity activity={activity} loading={query.isLoading || local.isLoading} apiAvailable={Boolean(data)} />
        {quickActions}
      </FadeIn>
      {data && <Card className="jm-panel">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div><h2 className="font-semibold">Festival plans</h2><p className="jm-muted">{data.plannedFestivalActivities ?? 0} saved activities</p></div>
          <div><h2 className="font-semibold">Upcoming reminders</h2>
            {data.upcomingReminders?.length ? <ul className="jm-muted">
              {data.upcomingReminders.map(({ id, title, scheduledFor }) => <li key={id}>{title} · {formatTimestamp(scheduledFor)}</li>)}
            </ul> : <p className="jm-muted">No upcoming reminders</p>}
          </div>
          <Button href="/dashboard/reminders">Open reminders</Button>
        </div>
      </Card>}
      {workflow}
    </div>
  );
}
