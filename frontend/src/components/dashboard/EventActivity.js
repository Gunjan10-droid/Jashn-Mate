import { History } from "lucide-react";
import Card from "@/components/ui/Card";
import EmptyState from "@/components/ui/EmptyState";
import Skeleton from "@/components/ui/Skeleton";
import { formatTimestamp } from "@/lib/dashboard-dates";

const activityLabels = {
  "event.created": "Event created",
  "event.updated": "Event updated",
  "event.completed": "Event completed",
  "event.cancelled": "Event cancelled",
  "event.deleted": "Event deleted",
  "plan.created": "Plan created",
  "plan.updated": "Plan updated",
  "gift.purchased": "Gift purchased",
  "reminder.sent": "Reminder sent",
};

export default function EventActivity({ activity, loading, apiAvailable }) {
  return (
    <Card className="jm-panel" aria-labelledby="jm-activity-title" aria-busy={loading}>
      <div className="jm-section-heading"><h2 id="jm-activity-title">Recent activity</h2></div>
      {activity.length ? (
        <ul className="jm-activity">
          {activity.map(({ id, type, title, occurredAt, local }) => (
            <li key={id}>
              <span className="jm-activity-dot" aria-hidden="true" />
              <div>
                <strong>{title}</strong>
                <p>{activityLabels[type]}{local && " · This browser"}</p>
              </div>
              <time dateTime={occurredAt}>{formatTimestamp(occurredAt)}</time>
            </li>
          ))}
        </ul>
      ) : loading ? (
        <div className="jm-placeholder-stack"><Skeleton /><Skeleton /></div>
      ) : (
        <EmptyState icon={History} title="No recent activity">
          {apiAvailable ? "Updates will appear here as you plan events." : "Festival plans created in this browser can appear here."}
        </EmptyState>
      )}
    </Card>
  );
}
