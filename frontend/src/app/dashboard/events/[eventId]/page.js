import { Suspense } from "react";
import EventRecord from "@/components/events/EventRecord";

async function EventDetails({ params }) {
  const { eventId } = await params;
  return <EventRecord eventId={eventId} />;
}

export default function EventDetailsPage({ params }) {
  return (
    <Suspense fallback={<p role="status">Loading event…</p>}>
      <EventDetails params={params} />
    </Suspense>
  );
}
