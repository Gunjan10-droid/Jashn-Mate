"use client";

import { useEffect, useRef, useState } from "react";
import Button from "@/components/ui/Button";

const recordingTypes = ["audio/webm;codecs=opus", "audio/ogg;codecs=opus", "audio/mp4"];

export default function RecordAudio({ onRecording, onBusyChange, disabled }) {
  const active = useRef(null);
  const [recording, setRecording] = useState(false);
  const [requesting, setRequesting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => () => {
    const current = active.current;
    active.current = null;
    clearTimeout(current?.timer);
    current?.stream?.getTracks().forEach((track) => track.stop());
  }, []);

  async function start() {
    if (disabled || active.current) return;
    setError("");
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setError("Recording is unavailable in this browser. Upload an audio file instead.");
      return;
    }
    const mimeType = recordingTypes.find((type) => MediaRecorder.isTypeSupported(type));
    if (!mimeType) {
      setError("This browser cannot record a supported audio format. Upload an audio file instead.");
      return;
    }
    const current = {};
    active.current = current;
    setRequesting(true);
    onBusyChange(true);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (active.current !== current) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }
      current.stream = stream;
      const recorder = new MediaRecorder(stream, { mimeType });
      current.recorder = recorder;
      const chunks = [];
      recorder.ondataavailable = ({ data }) => { if (data.size) chunks.push(data); };
      recorder.onerror = () => {
        if (active.current !== current) return;
        active.current = null;
        clearTimeout(current.timer);
        stream.getTracks().forEach((track) => track.stop());
        setRecording(false);
        onBusyChange(false);
        setError("The recording failed. Try again or upload an audio file.");
      };
      recorder.onstop = () => {
        clearTimeout(current.timer);
        stream.getTracks().forEach((track) => track.stop());
        if (active.current !== current) return;
        active.current = null;
        setRecording(false);
        onBusyChange(false);
        const type = (recorder.mimeType || mimeType).split(";")[0];
        const file = new File(chunks, "recording." + type.split("/")[1], { type });
        if (file.size) onRecording(file);
        else setError("No audio was recorded. Try again.");
      };
      recorder.start();
      current.timer = setTimeout(() => {
        if (recorder.state === "recording") recorder.stop();
      }, 120_000);
      setRecording(true);
      setRequesting(false);
    } catch {
      current.stream?.getTracks().forEach((track) => track.stop());
      if (active.current === current) {
        active.current = null;
        setError("The microphone could not be opened. Check browser permissions or upload a file.");
        setRequesting(false);
        onBusyChange(false);
      }
    }
  }

  return (
    <div className="grid gap-2">
      <div>{recording
        ? <Button onClick={() => {
          const recorder = active.current?.recorder;
          if (recorder?.state === "recording") recorder.stop();
        }}>Stop recording</Button>
        : <Button disabled={disabled || requesting} onClick={start}>{requesting ? "Opening microphone…" : "Start recording"}</Button>}</div>
      {recording && <p role="status">Recording for up to two minutes…</p>}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
