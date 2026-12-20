import { Suspense } from "react";
import PlannerPage from "@/components/planner/PlannerPage";

async function Selection({ searchParams }) {
  const params = await searchParams;
  return <PlannerPage key={JSON.stringify(params)} initialTab={params.view} created={params.created} />;
}

export default function Page({ searchParams }) {
  return <Suspense fallback={<p role="status">Loading event planning…</p>}><Selection searchParams={searchParams} /></Suspense>;
}
