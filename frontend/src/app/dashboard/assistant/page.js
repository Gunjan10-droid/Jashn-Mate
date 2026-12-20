import { Suspense } from "react";
import AssistantPage from "@/components/assistant/AssistantPage";

async function Context({ searchParams }) {
  const params = await searchParams;
  return <AssistantPage initial={params} />;
}

export default function Page({ searchParams }) {
  return <Suspense fallback={<p role="status">Loading assistant…</p>}><Context searchParams={searchParams} /></Suspense>;
}
