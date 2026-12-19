import { Snowflake } from "lucide-react";
import Card from "@/components/ui/Card";
import { daysBetween, formatDate } from "@/lib/dashboard-dates";

export default function FestivalCountdown({ festival, today }) {
  const days = today && festival ? daysBetween(today, festival.date) : null;
  return (
    <Card className="jm-countdown" aria-labelledby="jm-festival-title">
      <div className="jm-section-heading jm-section-heading--split">
        <h2 id="jm-festival-title">Next festival</h2>
        <Snowflake aria-hidden="true" />
      </div>
      {festival && days !== null ? (
        <div className="jm-festival-info">
          <div>
            <h3>{festival.name}</h3>
            <time dateTime={festival.date}>{formatDate(festival.date)}</time>
          </div>
          <div className="jm-festival-number">
            {days === 0 ? <strong className="jm-festival-today">Today</strong> : (
              <><strong>{days}</strong><span>{days === 1 ? "day to go" : "days to go"}</span></>
            )}
          </div>
        </div>
      ) : (
        <p className="jm-festival-note">{today ? "No upcoming verified date in the festival calendar." : "Checking festival dates…"}</p>
      )}
    </Card>
  );
}
