import { Suspense } from "react";
import GiftsPage from "@/components/gifts/GiftsPage";

async function Selection({ searchParams }) {
  const params = await searchParams;
  return <GiftsPage key={typeof params.target === "string" ? params.target : ""} target={params.target} />;
}

export default function Page({ searchParams }) {
  return <Suspense fallback={<p role="status">Loading gift planning…</p>}><Selection searchParams={searchParams} /></Suspense>;
}
