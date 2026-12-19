import { Suspense } from "react";
import CreateEvent from "@/components/events/CreateEvent";

async function WithDate({ searchParams }) {
  const { date } = await searchParams;
  return <CreateEvent initialDate={typeof date === "string" ? date : ""} />;
}
export default function CreateEventPage({ searchParams }) {
  return <Suspense fallback={<p role="status">Loading event form…</p>}><WithDate searchParams={searchParams} /></Suspense>;
}
