import { Suspense } from "react";
import FestivalPlanPage from "@/components/planner/FestivalPlanPage";

async function FestivalPlan({ params }) {
  const { festivalId, year } = await params;
  return <FestivalPlanPage festivalId={festivalId} year={year} />;
}

export default function Page({ params }) {
  return (
    <Suspense fallback={<p role="status">Loading festival plan…</p>}>
      <FestivalPlan params={params} />
    </Suspense>
  );
}
