"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { beginConnection, cognitoConfigured, finishConnection } from "@/lib/event-session";

export default function ConnectAccount() {
  const router = useRouter();
  const exchange = useRef(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    if (!exchange.current && (params.has("code") || params.has("error"))) {
      history.replaceState(history.state, "", location.pathname);
      exchange.current = finishConnection(params);
    }
    if (!exchange.current) return;
    let active = true;
    exchange.current.then(() => {
      if (active) router.replace("/dashboard/events");
    }, (error) => {
      if (active) setMessage(error.message);
    });
    return () => { active = false; };
  }, [router]);

  async function connect() {
    setMessage("");
    setBusy(true);
    try {
      await beginConnection();
    } catch {
      setMessage("Account sign-in could not start. Check the Cognito configuration and try again.");
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-md flex-col justify-center gap-4 p-6">
      <h1 className="text-2xl font-semibold">Connect your event account</h1>
      <p>Sign in with your Cognito account to save and manage private events.</p>
      {!cognitoConfigured && <p role="status">Event sign-in is awaiting Cognito configuration.</p>}
      {message && <p role="alert">{message}</p>}
      <button type="button" className="min-h-11 rounded-md bg-primary px-4 py-2 font-medium"
        disabled={!cognitoConfigured || busy} onClick={connect}>
        {busy ? "Opening sign-in…" : "Continue to sign-in"}
      </button>
      <Link href="/login" className="underline">Back to demo sign-in</Link>
    </main>
  );
}
