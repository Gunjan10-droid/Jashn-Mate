import Link from "next/link";
import { ArrowRight, ArrowUpRight } from "lucide-react";
import Card from "@/components/ui/Card";
import { dashboardLinks } from "@/lib/dashboard-navigation";

const steps = [
  { label: "Event creation", icon: dashboardLinks.events.icon, href: "/dashboard/events/create", action: "Create event" },
  { label: "Event planning", icon: dashboardLinks.planner.icon, href: dashboardLinks.planner.href, action: "View plans" },
  { label: "Calendar", icon: dashboardLinks.calendar.icon, href: dashboardLinks.calendar.href, action: "View calendar" },
  { label: "Gift management", icon: dashboardLinks.gifts.icon, href: dashboardLinks.gifts.href, action: "View gifts" },
  { label: "Navigation", icon: dashboardLinks.navigation.icon, href: dashboardLinks.navigation.href, action: "View routes" },
  { label: "Reminders", icon: dashboardLinks.reminders.icon, href: dashboardLinks.reminders.href, action: "View reminders" },
];

export default function WorkflowDiagram() {
  return (
    <Card className="jm-panel jm-workflow" aria-labelledby="jm-workflow-title">
      <div className="jm-section-heading"><h2 id="jm-workflow-title">Planning workflow</h2></div>
      <ol>
        {steps.map(({ label, icon: Icon, href, action }, index) => (
          <li key={label}>
            <span className="jm-icon-tile"><Icon aria-hidden="true" /></span>
            <strong>{label}</strong>
            {href ? <Link href={href}>{action} <ArrowUpRight aria-hidden="true" /></Link>
              : <span className="jm-muted">Coming later</span>}
            {index < steps.length - 1 && <ArrowRight className="jm-step-arrow" aria-hidden="true" />}
          </li>
        ))}
      </ol>
    </Card>
  );
}
