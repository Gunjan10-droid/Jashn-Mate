import { Suspense } from "react";
import EventRecord from "@/components/events/EventRecord";

async function EventPlan({ params }) {
  const { eventId } = await params;
  return <EventRecord eventId={eventId} planning />;
}

export default function EventPlanPage({ params }) {
  return (
    <Suspense fallback={<p role="status">Loading plan…</p>}>
      <EventPlan params={params} />
    </Suspense>
  );
}
