"use client";
import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { localDemoEnabled, signIn, signUp } from "@/lib/auth";

function GoogleLogin() {
  const params = useSearchParams();
  const error = params.get("error");
  return (
    <div className="rounded-2xl bg-surface p-6">
      <h1 className="text-2xl font-bold">Sign in</h1>
      <a className="mt-4 block rounded-full bg-primary px-6 py-3 font-medium"
        href={"/api/session/login?next=" + encodeURIComponent(params.get("next") ?? "/dashboard")}>
        Continue with Google
      </a>
      {error && <p role="alert" className="mt-3 text-sm">Google sign-in could not finish. Check the account configuration or try again.</p>}
    </div>
  );
}

export default function LoginPage() {
  const router = useRouter();
  const [isSignup, setIsSignup] = useState(false);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  function submit(e) {
    e.preventDefault();
    const result = isSignup ? signUp(name.trim(), email.trim(), password) : signIn(email.trim(), password);
    if (!result.ok) return setError(result.error);
    router.push("/dashboard");
  }

  const input = "mt-1 w-full rounded-lg border border-muted/40 bg-bg px-3 py-2 text-text";

  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center p-6">
      <Link href="/" className="mb-6 text-2xl font-bold">Jashn Mate</Link>
      <Suspense fallback={<p role="status">Loading sign-in…</p>}><GoogleLogin /></Suspense>
      {localDemoEnabled && <form onSubmit={submit} className="rounded-2xl bg-surface p-6">
        <h1 className="text-2xl font-bold">{isSignup ? "Create your account" : "Sign in"}</h1>
        <p className="mt-1 text-sm text-muted">Demo login for now. Any valid email works.</p>
        {isSignup && (
          <label className="mt-4 block text-sm text-muted">Your name
            <input className={input} value={name} onChange={(e) => setName(e.target.value)} />
          </label>
        )}
        <label className="mt-4 block text-sm text-muted">Email
          <input className={input} type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label className="mt-4 block text-sm text-muted">Password
          <input className={input} type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        <p className="mt-3 min-h-5 text-sm text-red-300" role="alert">{error}</p>
        <button className="mt-2 w-full rounded-full bg-primary px-6 py-3 font-medium">
          {isSignup ? "Create account" : "Sign in"}
        </button>
        <p className="mt-4 text-sm text-muted">
          {isSignup ? "Already registered?" : "New here?"}{" "}
          <button type="button" className="underline" onClick={() => { setIsSignup(!isSignup); setError(""); }}>
            {isSignup ? "Sign in instead" : "Create an account"}
          </button>
        </p>
      </form>}
    </main>
  );
}