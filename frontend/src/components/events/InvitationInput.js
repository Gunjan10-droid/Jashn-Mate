"use client";

import { useEffect, useEffectEvent, useId, useRef, useState } from "react";
import Image from "next/image";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import { cancelExtraction, invitationContentType, readExtraction, startExtraction, uploadInvitation } from "@/services/events.service";
import { EventError } from "./EventStates";
import RecordAudio from "./RecordAudio";

const methods = [
  ["text", "Text"],
  ["audio", "Voice"],
  ["image", "Image"],
  ["pdf", "PDF"],
];

const terminalStatuses = ["succeeded", "failed", "cancelled"];

const fileTypes = {
  audio: {
    formats: ["audio/webm", "audio/ogg", "audio/wav", "audio/x-wav", "audio/wave", "audio/vnd.wave", "audio/mpeg", "audio/mp4", "audio/x-m4a", "audio/m4a"],
    extensions: [".webm", ".ogg", ".wav", ".mp3", ".mp4", ".m4a"],
    label: "audio file",
    maxMiB: 20,
  },
  image: { formats: ["image/jpeg", "image/png"], extensions: [".jpg", ".jpeg", ".png"], label: "JPG or PNG image", maxMiB: 8 },
  pdf: { formats: ["application/pdf"], extensions: [".pdf"], label: "PDF", maxMiB: 20 },
};

export default function InvitationInput({ access, onApply }) {
  const { ready, apiConfigured, local } = access;
  const id = useId();
  const queryClient = useQueryClient();
  const [method, setMethod] = useState("text");
  const [text, setText] = useState("");
  const [selections, setSelections] = useState({});
  const [recordingBusy, setRecordingBusy] = useState(false);
  const [progress, setProgress] = useState("");
  const [error, setError] = useState(null);
  const [jobId, setJobId] = useState(null);
  const [uploadId, setUploadId] = useState(null);
  const task = useRef(null);
  const textAttempt = useRef(null);
  const previews = useRef(new Map());
  const picker = useRef(null);

  useEffect(() => {
    const urls = previews.current;
    return () => {
      task.current?.abort();
      task.current = null;
      for (const url of urls.values()) URL.revokeObjectURL(url);
      urls.clear();
    };
  }, []);

  const query = useQuery({
    queryKey: ["event-extraction", jobId],
    queryFn: ({ signal }) => readExtraction(jobId, signal),
    enabled: ready && Boolean(jobId),
    refetchInterval: ({ state }) => state.error || terminalStatuses.includes(state.data?.status)
      ? false : state.data?.status === "processing" ? 8000 : 4000,
    staleTime: Infinity,
  });
  const cancel = useMutation({
    mutationFn: async (id) => {
      await queryClient.cancelQueries({ queryKey: ["event-extraction", id], exact: true });
      return cancelExtraction(id);
    },
    onSuccess: (result, id) => queryClient.setQueryData(["event-extraction", id], result),
    onError: (_, id) => queryClient.invalidateQueries({ queryKey: ["event-extraction", id], exact: true }),
  });
  const job = query.data;
  const applied = useRef(null);
  const applyResult = useEffectEvent((result, sourceType) => onApply(result, sourceType));
  useEffect(() => {
    if (job?.status === "succeeded" && applied.current !== job.id) {
      applied.current = job.id;
      applyResult(job.result, job.sourceType);
    }
  }, [job]);
  const running = Boolean(progress || (jobId && !query.isError && !terminalStatuses.includes(job?.status)));
  const { file, previewUrl } = selections[method] ?? {};
  const type = fileTypes[method];

  function resetExtraction() {
    setError(null);
    cancel.reset();
    setJobId(null);
    setUploadId(null);
  }

  function selectFile(nextFile) {
    resetExtraction();
    const previous = previews.current.get(method);
    if (previous) {
      URL.revokeObjectURL(previous);
      previews.current.delete(method);
    }

    if (nextFile && (!type.formats.includes(invitationContentType(nextFile))
      || !nextFile.size || nextFile.size > type.maxMiB * 1024 ** 2)) {
      setSelections((current) => ({ ...current, [method]: null }));
      setError(new Error("Choose a non-empty " + type.label + " up to " + type.maxMiB + " MiB."));
      return;
    }

    const url = nextFile && method !== "pdf" ? URL.createObjectURL(nextFile) : null;
    if (url) previews.current.set(method, url);
    setSelections((current) => ({ ...current, [method]: { file: nextFile, previewUrl: url } }));
  }

  function changeMethod(value) {
    if (value === method) return;
    task.current?.abort();
    task.current = null;
    setMethod(value);
    setProgress("");
    setRecordingBusy(false);
    resetExtraction();
  }

  function moveTabFocus(event, index) {
    const last = methods.length - 1;
    const next = {
      ArrowLeft: index === 0 ? last : index - 1,
      ArrowRight: index === last ? 0 : index + 1,
      Home: 0,
      End: last,
    }[event.key];
    if (typeof next !== "number") return;
    event.preventDefault();
    event.currentTarget.parentElement.children[next].focus();
    changeMethod(methods[next][0]);
  }

  async function extract(submission) {
    submission.preventDefault();
    if (!ready || running || recordingBusy || task.current || (method === "text" ? !text.trim() : !file)) return;
    setError(null);
    cancel.reset();
    setJobId(null);
    const controller = new AbortController();
    task.current = controller;

    try {
      const description = text.trim();
      if (method === "text" && textAttempt.current?.description !== description) {
        textAttempt.current = { description, id: crypto.randomUUID() };
      }
      let input = { sourceType: method, text: description, requestId: textAttempt.current?.id };
      if (method !== "text") {
        setProgress(uploadId ? "Starting extraction…" : "Uploading invitation…");
        const uploaded = uploadId ?? await uploadInvitation(method, file, controller.signal);
        controller.signal.throwIfAborted();
        setUploadId(uploaded);
        input = { sourceType: method, uploadId: uploaded };
      }
      setProgress("Starting extraction…");
      const result = await startExtraction(input, controller.signal);
      controller.signal.throwIfAborted();
      setJobId(result.id);
      textAttempt.current = null;
      setUploadId(null);
    } catch (failure) {
      if (!controller.signal.aborted) {
        if (failure.status && failure.status < 500) setUploadId(null);
        setError(failure);
      }
    } finally {
      if (task.current === controller) {
        task.current = null;
        setProgress("");
      }
    }
  }

  return (
    <Card className="jm-panel">
      <h2 className="mb-2 text-lg font-semibold">Extract invitation details</h2>
      <p className="mb-4 jm-muted">Use an invitation or enter event details in the confirmation form.</p>
      <div role="tablist" aria-label="Invitation input method" className="mb-4 grid grid-cols-4 gap-1 sm:gap-2">
        {methods.map(([value, label], index) => (
          <Button key={value} id={id + "-tab-" + value} role="tab"
            aria-selected={method === value} aria-controls={id + "-panel-" + value}
            tabIndex={method === value ? 0 : -1} variant={method === value ? "primary" : "secondary"}
            className="min-w-0 px-1" onClick={() => changeMethod(value)}
            onKeyDown={(event) => moveTabFocus(event, index)}>
            {label}
          </Button>
        ))}
      </div>
      {!ready && (
        <div className="jm-data-notice mb-4">
          <p role="status">{local ? "Live extraction is unavailable in the local workspace. Enter event details manually." : apiConfigured
            ? "Connect your account to extract invitations and save events."
            : "Live extraction and event saving are unavailable until the event API is configured."}</p>
          {apiConfigured && !local && <Button variant="text" href="/login/connect">Connect account</Button>}
        </div>
      )}
      {methods.map(([value]) => (
        <div key={value} id={id + "-panel-" + value} role="tabpanel" aria-labelledby={id + "-tab-" + value}
          hidden={method !== value}>
          {method === value && (
            <form onSubmit={extract} className="grid gap-4">
              {method === "text" ? (
                <label className="text-sm font-medium">Event description
                  <textarea value={text} maxLength={8000} rows={4} disabled={running}
                    onChange={(event) => {
                      setText(event.target.value);
                      resetExtraction();
                    }}
                    className="mt-1 block w-full rounded-md border border-[var(--jm-line)] p-3" />
                </label>
              ) : (
                <div className="grid gap-3">
                  {method === "audio" && <RecordAudio disabled={running} onRecording={selectFile} onBusyChange={setRecordingBusy} />}
                  <div className="rounded-md border border-dashed border-[var(--jm-line)] p-4"
                    onDragOver={(event) => {
                      event.preventDefault();
                      event.dataTransfer.dropEffect = running || recordingBusy ? "none" : "copy";
                    }}
                    onDrop={(event) => {
                      event.preventDefault();
                      if (!running && !recordingBusy) selectFile(event.dataTransfer.files[0] ?? null);
                    }}>
                    <input ref={picker} hidden type="file" accept={[...type.formats, ...type.extensions].join(",")}
                      disabled={running || recordingBusy} onChange={(event) => {
                        selectFile(event.target.files?.[0] ?? null);
                        event.target.value = "";
                      }} />
                    <Button disabled={running || recordingBusy} onClick={() => picker.current?.click()}>
                      Choose {type.label}
                    </Button>
                    <p className="jm-muted mt-2">Or drop a file here. Maximum {type.maxMiB} MiB.</p>
                    {file && <p className="jm-muted mt-2 break-all" role="status">Selected: {file.name}</p>}
                  </div>
                  {method === "audio" && previewUrl && (
                    <audio className="w-full" controls preload="metadata" src={previewUrl} aria-label="Audio preview" />
                  )}
                  {method === "image" && previewUrl && (
                    <Image src={previewUrl} alt="Preview of the selected invitation" width={480} height={320}
                      unoptimized className="h-auto max-h-64 w-auto max-w-full rounded-md border border-[var(--jm-line)] object-contain" />
                  )}
                </div>
              )}
              <div><Button type="submit" disabled={!ready || running || recordingBusy || (method === "text" ? !text.trim() : !file)}>
                Extract details
              </Button></div>
              {running && <p role="status">{progress || "Processing your invitation…"}</p>}
              {jobId && !terminalStatuses.includes(job?.status) && (
                <div><Button variant="secondary" disabled={cancel.isPending} onClick={() => cancel.mutate(jobId)}>
                  {cancel.isPending ? "Cancelling…" : "Cancel extraction"}
                </Button></div>
              )}
              <EventError error={error ?? cancel.error ?? query.error} reload={query.isError ? () => query.refetch() : undefined} />
              {job?.status === "cancelled" && <p role="status">Extraction cancelled.</p>}
              {job?.status === "failed" && <p className="jm-error" role="alert">{job.message}</p>}
              {job?.status === "succeeded" && (
                <p role="status">Invitation details are in the form below. Review and edit them before saving.</p>
              )}
            </form>
          )}
        </div>
      ))}
    </Card>
  );
}
