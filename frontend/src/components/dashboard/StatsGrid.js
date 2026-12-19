import { CalendarDays, CircleCheck, Clock3, ListTodo } from "lucide-react";
import Card from "@/components/ui/Card";
import StatsCard from "./StatsCard";

const metrics = [
  ["totalEvents", "Total events", "All saved events", CalendarDays],
  ["upcomingEvents", "Upcoming", "Starts now or later", Clock3],
  ["completedEvents", "Completed", "Marked complete", CircleCheck],
  ["pendingEvents", "Pending", "Awaiting an event plan", ListTodo],
];

export default function StatsGrid({ statistics, loading }) {
  return (
    <section aria-labelledby="jm-stats-title">
      <div className="jm-section-heading">
        <h2 id="jm-stats-title">Events at a glance</h2>
      </div>
      <Card as="dl" className="jm-stats-grid" aria-busy={loading}>
        {metrics.map(([key, label, description, icon]) => (
          <StatsCard key={key} label={label} description={description} icon={icon}
            value={statistics?.[key]} loading={loading} />
        ))}
      </Card>
    </section>
  );
}
