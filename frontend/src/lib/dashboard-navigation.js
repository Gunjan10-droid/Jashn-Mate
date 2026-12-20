import {
  Bell, CalendarDays, CalendarRange, ClipboardList, Gift, LayoutDashboard,
  MapPin, MessageCircle, Settings, TreePine,
} from "lucide-react";
import { modules } from "@/lib/modules";

const details = {
  events: { label: "My Events", icon: CalendarDays, ready: true },
  festival: { label: "Festival Celebrations", icon: TreePine, ready: true },
  planner: { label: "Event Planning", icon: ClipboardList, ready: true },
  calendar: { label: "Calendar", icon: CalendarRange, ready: true },
  gifts: { label: "Gift Management", icon: Gift, ready: true },
  navigation: { label: "Navigation", icon: MapPin, ready: true },
  reminders: { label: "Reminders", icon: Bell, ready: true },
  assistant: { label: "AI Assistant", icon: MessageCircle, ready: true },
  settings: { label: "Settings", icon: Settings, ready: true },
  santa: { label: "Secret Santa", icon: MessageCircle, ready: true },
};

export const dashboardLinks = Object.fromEntries(
  Object.entries(details).map(([id, detail]) => {
    const feature = modules.find((item) => item.id === id);
    const href = feature || id === "assistant" || id === "settings" ? "/dashboard/" + id : null;
    return [id, { ...detail, href, available: Boolean(detail.ready && href) }];
  }),
);

export const dashboardHome = { label: "Dashboard", icon: LayoutDashboard, href: "/dashboard", available: true };

export function isDashboardRouteActive(pathname, href) {
  return Boolean(href && (pathname === href
    || (href !== dashboardHome.href && pathname?.startsWith(href + "/"))));
}
