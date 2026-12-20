"use client";

import { useCallback, useState } from "react";
import Notifications, { BrowserAlerts } from "@/components/reminders/Notifications";
import Modal from "@/components/ui/Modal";
import { useDashboardSession } from "./DashboardSession";
import Header from "./Header";
import MobileNavigation from "./MobileNavigation";
import Sidebar, { DashboardBrand } from "./Sidebar";

export default function DashboardShell({ children }) {
  const { user, signOut, error } = useDashboardSession();
  const [collapsed, setCollapsed] = useState(false);
  const [modal, setModal] = useState(null);
  const closeModal = useCallback(() => setModal(null), []);

  return (
    <div className={"jm-shell" + (collapsed ? " jm-shell--collapsed" : "")}>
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
