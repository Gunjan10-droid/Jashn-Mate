"use client";

import { createContext, useContext, useEffect, useMemo, useState, useSyncExternalStore } from "react";
import { useRouter } from "next/navigation";
import { getUser, localDemoEnabled, signOut } from "@/lib/auth";
import { endConnection, getConnectedSession, refreshConnection, sessionEvent } from "@/lib/event-session";
import QueryProvider from "@/providers/QueryProvider";

const SessionContext = createContext({ user: null });

export function useDashboardSession() {
  return useContext(SessionContext);
}

export function useDashboardUser() {
  return useDashboardSession().user;
}

function subscribe(callback) {
  window.addEventListener("storage", callback);
  window.addEventListener(sessionEvent, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(sessionEvent, callback);
  };
}

function snapshot() {
  const user = getConnectedSession()?.user ?? getUser();
  return user?.email ? JSON.stringify(user) : "null";
}

export default function DashboardSession({ children }) {
  const router = useRouter();
  const stored = useSyncExternalStore(subscribe, snapshot, () => null);
  const [checked, setChecked] = useState(false);
  const [error, setError] = useState("");
  const [signingOut, setSigningOut] = useState(false);
  const user = useMemo(() => checked && stored ? JSON.parse(stored) : null, [checked, stored]);

  useEffect(() => {
    let active = true;
    function check() {
      refreshConnection().then(() => {
        if (!active) return;
        setChecked(true);
        setError("");
      }, () => {
        if (!active) return;
        setError("Could not check your session. Reconnect and try again.");
      });
    }
    check();
    const timer = window.setInterval(check, 30_000);
    window.addEventListener("focus", check);
    return () => {
      active = false;
      window.clearInterval(timer);
      window.removeEventListener("focus", check);
    };
  }, []);

  useEffect(() => {
    if (checked && !user && !signingOut && !error) {
      router.replace("/login?next=" + encodeURIComponent(location.pathname + location.search));
    }
  }, [checked, user, signingOut, error, router]);

  async function handleSignOut() {
    setSigningOut(true);
    try {
      if (!user?.sub && localDemoEnabled) {
        signOut();
        router.replace("/");
        return;
      }
      await endConnection();
    } catch {
      setError("Sign-out failed. Try again.");
      setSigningOut(false);
    }
  }

  return (
    <SessionContext.Provider value={{ user, signOut: handleSignOut, error }}>
      <QueryProvider key={user?.sub ?? user?.email}>{children}</QueryProvider>
    </SessionContext.Provider>
  );
}
