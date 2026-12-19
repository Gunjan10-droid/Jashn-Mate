import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";

export function EventAccessNotice({ apiConfigured }) {
  return (
    <Card className="jm-panel">
      <p className="jm-muted">
        {apiConfigured ? "Connect your account to load and save private events." : "The event API is awaiting configuration."}
      </p>
      {apiConfigured && <Button className="mt-3" href="/login/connect">Connect account</Button>}
    </Card>
  );
}

export function EventError({ error, reload }) {
  if (!error) return null;
  const message = error.kind === "authentication"
    ? "Your event session has expired. Sign in again."
    : error.kind === "authorization" ? "This account cannot access this resource."
    : error.message;
  return (
    <div className="jm-error" role="alert">
      <span>{message}</span>
      {error.kind === "authentication"
        ? <Button href="/login/connect">Sign in again</Button>
        : reload && <Button onClick={reload}>Reload</Button>}
    </div>
  );
}
