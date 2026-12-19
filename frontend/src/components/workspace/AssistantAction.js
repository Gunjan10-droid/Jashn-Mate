"use client";

import { useState, useSyncExternalStore } from "react";
import { useRouter } from "next/navigation";
import Button from "@/components/ui/Button";
import { acknowledgeSuggestion, assistantChange, assistantSuggestionSnapshot, prepareAssistantRequest } from "@/lib/assistant-contract";

function subscribe(callback) {
  window.addEventListener(assistantChange, callback);
  return () => window.removeEventListener(assistantChange, callback);
}

export default function AssistantAction({ kind, target, context, onApply }) {
  const router = useRouter();
  const [error, setError] = useState("");
  const snapshot = useSyncExternalStore(subscribe, assistantSuggestionSnapshot, () => "");
  const data = snapshot ? JSON.parse(snapshot) : null;
  const output = data?.acknowledged.includes(target) ? null : data?.output;
  const schedule = kind === "event" && output?.kind === "schedule" ? output.value : null;
  const suggestion = schedule ? schedule.find(({ id }) => id === target)?.plan
    : output?.kind === kind && data?.request.target === target ? output.value : null;

  function open() {
    try {
      prepareAssistantRequest(kind, target, kind === "event" ? { ...context, sameDay: context.sameDay.slice(0, 20) } : context, location.pathname);
      router.push("/dashboard/santa");
    } catch {
      setError("The assistant context could not be prepared.");
    }
  }

  return <div className="grid gap-2">
    <div><Button onClick={open}>{kind === "gift" ? "Ask AI Assistant" : "Plan with AI Assistant"}</Button></div>
    <p className="jm-muted">Context handoff is available. Suggestions require the AI/Santa integration.</p>
    {error && <p role="alert">{error}</p>}
    {suggestion && <div className="grid gap-2">
      <p className="font-medium">Review suggested changes</p>
      <ul className="list-disc ps-5 text-sm">
        {Object.entries(suggestion).map(([key, value]) => <li key={key}>{key.replace(/[A-Z]/g, (letter) => " " + letter.toLowerCase())}: {Array.isArray(value) ? value.join(", ") : value === null ? "Unspecified" : String(value)}</li>)}
      </ul>
      {schedule && <ol className="list-decimal ps-5 text-sm">
        {schedule.map(({ id, plan }) => <li key={id}>{id === target ? context.name
          : <a className="underline" href={"/dashboard/planner/" + id}>{context.sameDay.find((item) => item.id === id)?.name ?? "Open event"}</a>}
          {plan.attendanceTime && " · " + plan.attendanceTime}</li>)}
      </ol>}
      <div className="flex flex-wrap gap-2">
        <Button onClick={() => { onApply(suggestion); acknowledgeSuggestion(target); }}>Use in editable form</Button>
        <Button onClick={() => acknowledgeSuggestion(target)}>Dismiss</Button>
      </div>
    </div>}
  </div>;
}
