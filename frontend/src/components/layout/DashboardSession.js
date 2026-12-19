"use client";

import { createContext, useContext, useEffect, useMemo, useRef, useSyncExternalStore } from "react";
import { useRouter } from "next/navigation";
import { getUser, signOut } from "@/lib/auth";
import { endConnection, getConnectedSession } from "@/lib/event-session";
import QueryProvider from "@/providers/QueryProvider";

const SessionContext = createContext({ user: null });
const sessionEvent = "jashn-mate-session-change";

export function useDashboardSession() {
  return useContext(SessionContext);
}

export function useDashboardUser() {
  return useDashboardSession().user;
}

function subscribeToSession(callback) {
  window.addEventListener("storage", callback);
  window.addEventListener(sessionEvent, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(sessionEvent, callback);
  };
}

function getSessionSnapshot() {
  const connected = getConnectedSession();
  if (connected) return JSON.stringify(connected.user);
  const user = getUser();
  return typeof user?.email === "string"
    ? JSON.stringify({ email: user.email, name: typeof user.name === "string" ? user.name : "" })
    : "null";
}

export default function DashboardSession({ children }) {
  const router = useRouter();
  const snapshot = useSyncExternalStore(subscribeToSession, getSessionSnapshot, () => null);
  const signingOut = useRef(false);
  const user = useMemo(() => snapshot === null ? null : JSON.parse(snapshot), [snapshot]);

  useEffect(() => {
    if (snapshot === "null" && !signingOut.current) router.replace("/login");
  }, [router, snapshot]);

  function handleSignOut() {
    signingOut.current = true;
    signOut();
    if (!endConnection()) router.replace("/");
    window.dispatchEvent(new Event(sessionEvent));
  }

  return (
    <SessionContext.Provider value={{ user, signOut: handleSignOut }}>
      <QueryProvider key={user?.sub ?? user?.email}>{children}</QueryProvider>
    </SessionContext.Provider>
  );
}
