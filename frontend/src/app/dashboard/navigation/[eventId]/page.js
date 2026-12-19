import { Suspense } from "react";
import NavigationPage from "@/components/navigation/NavigationPage";

async function EventNavigation({ params }) {
  const { eventId } = await params;
  return <NavigationPage eventId={eventId} />;
}

export default function Page({ params }) {
  return (
    <Suspense fallback={<p role="status">Loading route…</p>}>
      <EventNavigation params={params} />
    </Suspense>
  );
}
