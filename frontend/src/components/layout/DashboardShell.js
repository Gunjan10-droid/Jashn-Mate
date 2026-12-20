"use client";

import { useCallback, useState } from "react";
import Notifications, { BrowserAlerts } from "@/components/reminders/Notifications";
import Modal from "@/components/ui/Modal";
import { useDashboardSession } from "./DashboardSession";
import EventThemeSync from "@/components/theme/EventThemeSync";
import { useFestiveTheme } from "@/components/theme/FestiveTheme";
import { shellStyle } from "@/lib/festive-theme";
import Header from "./Header";
import MobileNavigation from "./MobileNavigation";
import Sidebar, { DashboardBrand } from "./Sidebar";

function ShellInner({ children }) {
  const { user, signOut, error } = useDashboardSession();
  const { id } = useFestiveTheme();
  const [collapsed, setCollapsed] = useState(false);
  const [modal, setModal] = useState(null);
  const closeModal = useCallback(() => setModal(null), []);

  return (
    <div className={"jm-shell" + (collapsed ? " jm-shell--collapsed" : "")} data-festival={id} style={shellStyle(id)}>
      <EventThemeSync />
      {user ? (
        <>
          <a className="jm-skip-link" href="#dashboard-content">Skip to content</a>
          <Sidebar collapsed={collapsed} onToggle={() => setCollapsed((value) => !value)} />
        </>
      ) : (
        <div className="jm-session">
          <DashboardBrand />
          <p role={error ? "alert" : "status"}>{error || "Checking your session…"}</p>
        </div>
      )}
      <div className="jm-workspace" hidden={!user}>
        {user && (
          <Header user={user} modal={modal}
            onMenu={() => setModal("navigation")} onNotifications={() => setModal("notifications")}
            onSignOut={signOut} />
        )}
        {user && error && <p role="alert">{error}</p>}
        <BrowserAlerts />
        {children}
        {user && modal === "notifications" && (
          <Modal title="Notifications" onClose={closeModal}><Notifications /></Modal>
        )}
      </div>
      {user && modal === "navigation" && <MobileNavigation onClose={closeModal} />}
    </div>
  );
}

export default function DashboardShell({ children }) {
  return <ShellInner>{children}</ShellInner>;
}
