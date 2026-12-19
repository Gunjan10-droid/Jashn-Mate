import { ArrowUpRight, CalendarDays, Gift, MapPin } from "lucide-react";
import Link from "next/link";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import EmptyState from "@/components/ui/EmptyState";
import Skeleton from "@/components/ui/Skeleton";
import { dashboardLinks } from "@/lib/dashboard-navigation";
import { formatTimestamp } from "@/lib/dashboard-dates";

const dateTile = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short" });

export default function UpcomingEvents({ events, loading, linked }) {
  return (
    <Card className="jm-panel jm-upcoming" aria-labelledby="jm-upcoming-title" aria-busy={loading}>
      <div className="jm-section-heading jm-section-heading--split">
        <h2 id="jm-upcoming-title">Upcoming events</h2>
        <Button href={dashboardLinks.events.href} variant="text">
          All events <ArrowUpRight aria-hidden="true" />
        </Button>
      </div>
      {loading ? (
        <div className="jm-placeholder-stack"><Skeleton /><Skeleton /><Skeleton /></div>
      ) : events?.length ? (
        <ul className="jm-event-list">
          {events.map((event) => {
            const parts = dateTile.formatToParts(new Date(event.startsAt));
            return (
              <li key={event.id} className="jm-event">
                <div className="jm-date-tile" aria-hidden="true">
                  <strong>{parts.find(({ type }) => type === "day")?.value}</strong>
                  <span>{parts.find(({ type }) => type === "month")?.value}</span>
                </div>
                <div className="jm-event-details">
                  <h3>{linked ? <Link className="underline-offset-2 hover:underline" href={"/dashboard/events/" + event.id}>{event.name}</Link> : event.name}</h3>
                  <p>{event.category} <span aria-hidden="true">·</span>{" "}
                    <time dateTime={event.startsAt}>{formatTimestamp(event.startsAt)}</time>
                  </p>
                  {event.venue && <p><MapPin aria-hidden="true" /> {event.venue}</p>}
                </div>
                <div className="jm-event-status">
                  <Badge tone={event.status === "planned" ? "pine" : "gold"}>
                    {event.status === "planned" ? "Planned" : "Pending"}
                  </Badge>
                  <span>{event.giftRequired && <Gift aria-hidden="true" />}{event.giftRequired === null ? "Gift unspecified" : event.giftRequired ? "Gift required" : "No gift needed"}</span>
                </div>
              </li>
            );
          })}
        </ul>
      ) : (
        <EmptyState icon={CalendarDays} title={events ? "No upcoming events" : "Event schedule unavailable"}>
          {events ? "Scheduled events will appear here." : "Open My Events to connect your event account."}
        </EmptyState>
      )}
    </Card>
  );
}
