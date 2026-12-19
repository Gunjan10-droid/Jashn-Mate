import { TriangleAlert } from "lucide-react";
import Button from "./Button";

const messages = {
  authentication: "The dashboard API requires a valid API session.",
  authorization: "This account does not have access to dashboard data.",
  validation: "The dashboard API rejected the request.",
  network: "Check your connection and try again.",
  timeout: "The dashboard API took too long to respond.",
  server: "The dashboard service is temporarily unavailable.",
  response: "The dashboard service returned an unexpected response.",
  unavailable: "The dashboard API address is unavailable.",
};

export default function ErrorState({ error, onRetry, retrying }) {
  return (
    <div className="jm-error">
      <div role="alert">
        <p><TriangleAlert aria-hidden="true" /> <strong>Dashboard data could not load</strong></p>
        <p>{messages[error?.kind] ?? "Try loading the dashboard again."}</p>
      </div>
      {onRetry && (
        <Button onClick={onRetry} disabled={retrying}>{retrying ? "Retrying…" : "Try again"}</Button>
      )}
    </div>
  );
}
