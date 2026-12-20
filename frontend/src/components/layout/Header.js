"use client";

import { Suspense } from "react";
import { usePathname } from "next/navigation";
import { ArrowUpRight, Bell, LogOut, Menu, TreePine, UserRound } from "lucide-react";
import { useWorkspaceQuery } from "@/hooks/useWorkspace";
import Button from "@/components/ui/Button";
import ThemePicker from "@/components/theme/ThemePicker";
import Garland from "@/components/theme/Garland";
import { dashboardHome, dashboardLinks, isDashboardRouteActive } from "@/lib/dashboard-navigation";

function DashboardRouteTitle() {
  const pathname = usePathname();
  const page = Object.values(dashboardLinks).find(({ href }) => isDashboardRouteActive(pathname, href));

  return <span>{page?.label ?? dashboardHome.label}</span>;
}

export default function Header({ user, onMenu, onNotifications, onSignOut, modal }) {
  const preferences = useWorkspaceQuery(["preferences"], user.sub ? "/me" : null);
  const name = preferences.data?.displayName || user.name?.trim();
  const label = name || user.email;
  const initials = label ? label.split(/\s+/).slice(0, 2).map((part) => Array.from(part)[0]).join("").toUpperCase() : "";

  return (
    <header className="jm-header">
      <Garland />
      <div className="jm-header-inner">
        <div className="jm-header-title">
          <Button variant="icon" className="jm-menu-toggle" aria-label="Open navigation"
            aria-haspopup="dialog" aria-expanded={modal === "navigation"} onClick={onMenu}>
            <Menu aria-hidden="true" />
          </Button>
          <Suspense fallback={<span>{dashboardHome.label}</span>}>
            <DashboardRouteTitle />
          </Suspense>
        </div>
        <div className="jm-header-actions">
          <ThemePicker />
          <Button href={dashboardLinks.festival.href} className="jm-header-plan">
            <TreePine aria-hidden="true" /> Plan a celebration <ArrowUpRight aria-hidden="true" />
          </Button>
          <Button variant="icon" aria-label="Notifications" aria-haspopup="dialog"
            aria-expanded={modal === "notifications"} onClick={onNotifications}>
            <Bell aria-hidden="true" />
          </Button>
          <div className="jm-profile" title={label}>
            <span className="jm-avatar" aria-hidden="true">{initials || <UserRound />}</span>
            <span className="jm-profile-name" aria-hidden="true">{label}</span>
            <span className="jm-sr-only">Signed in as {label}</span>
          </div>
          <Button variant="icon" aria-label="Sign out" title="Sign out" onClick={onSignOut}>
            <LogOut aria-hidden="true" />
          </Button>
        </div>
      </div>
    </header>
  );
}
