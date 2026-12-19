import { ArrowUpRight, CalendarPlus } from "lucide-react";
import Card from "@/components/ui/Card";
import Button from "@/components/ui/Button";
import { dashboardLinks } from "@/lib/dashboard-navigation";

const actions = [
  { label: "Create an event", icon: CalendarPlus, href: "/dashboard/events/create" },
  { label: "View calendar", icon: dashboardLinks.calendar.icon, href: dashboardLinks.calendar.href },
  { label: "Open event planning", icon: dashboardLinks.planner.icon, href: dashboardLinks.planner.href },
];

export default function QuickActions() {
  return (
    <Card className="jm-panel" aria-labelledby="jm-quick-title">
      <div className="jm-section-heading"><h2 id="jm-quick-title">Quick actions</h2></div>
      <ul className="jm-quick-actions">
        {actions.map(({ label, icon: Icon, href }) => (
          <li key={label}>
            <Button href={href} disabled={!href} variant="action">
              <Icon aria-hidden="true" />
              <span>{label}</span>
              {href ? <ArrowUpRight aria-hidden="true" /> : <small>Coming later</small>}
            </Button>
          </li>
        ))}
      </ul>
    </Card>
  );
}
