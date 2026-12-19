"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import Button from "@/components/ui/Button";
import RecordAudio from "@/components/events/RecordAudio";
import { EventError } from "@/components/events/EventStates";
import { useEventAccess } from "@/hooks/useEvents";
import { readExtraction, startExtraction, uploadInvitation } from "@/services/events.service";

export default function PlanVoice({ onText }) {
  const { connected, apiConfigured } = useEventAccess();
  const [recording, setRecording] = useState(null);
  const [busy, setBusy] = useState(false);
  const [starting, setStarting] = useState(false);
  const [job, setJob] = useState(null);
  const [error, setError] = useState(null);
  const result = useQuery({
    queryKey: ["plan-transcript", job], enabled: Boolean(job),
    queryFn: ({ signal }) => readExtraction(job, signal),
    refetchInterval: ({ state }) => state.error || ["succeeded", "failed"].includes(state.data?.status) ? false : 4000,
  });
  const waiting = starting || (job && !result.isError && !["succeeded", "failed"].includes(result.data?.status));

  async function transcribe() {
    setStarting(true);
    setError(null);
    setJob(null);
    try {
      const uploadId = await uploadInvitation("audio", recording);
      setJob((await startExtraction({ sourceType: "audio", uploadId, purpose: "notes" })).id);
    } catch (failure) {
      setError(failure);
    } finally {
      setStarting(false);
    }
  }

  if (!connected || !apiConfigured) return <p className="jm-muted">Voice transcription requires a connected account and the live API.</p>;
  return <div className="grid gap-2">
    <RecordAudio disabled={waiting} onBusyChange={setBusy} onRecording={(file) => { setRecording(file); setJob(null); }} />
    {recording && <div><Button disabled={busy || waiting} onClick={transcribe}>Transcribe recording</Button></div>}
    {waiting && <p role="status">Transcribing recording…</p>}
    <EventError error={error ?? result.error} reload={result.isError ? () => result.refetch() : undefined} />
    {result.data?.status === "failed" && <p role="alert">{result.data.message}</p>}
    {result.data?.status === "succeeded" && result.data.result?.notes && <div>
      <p>{result.data.result.notes}</p>
      <Button onClick={() => { onText(result.data.result.notes); setJob(null); setRecording(null); }}>Add transcript to notes</Button>
    </div>}
  </div>;
}
