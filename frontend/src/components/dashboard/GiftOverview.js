import { Gift } from "lucide-react";
import Card from "@/components/ui/Card";
import Skeleton from "@/components/ui/Skeleton";
import StatsCard from "./StatsCard";

export default function GiftOverview({ gifts, loading }) {
  const progress = gifts?.required ? Math.round(gifts.purchased / gifts.required * 100) : 0;
  return (
    <Card className="jm-panel jm-gifts" aria-labelledby="jm-gifts-title" aria-busy={loading}>
      <div className="jm-section-heading jm-section-heading--split">
        <h2 id="jm-gifts-title">Gift preparation</h2>
        <Gift aria-hidden="true" />
      </div>
      <dl className="jm-gift-stats">
        <StatsCard label="Required" value={gifts?.required} loading={loading} />
        <StatsCard label="Purchased" value={gifts?.purchased} loading={loading} />
        <StatsCard label="Pending" value={gifts?.pending} loading={loading} />
      </dl>
      {gifts?.planned != null && <p className="jm-muted mb-2">{gifts.planned} planned gifts</p>}
      {loading ? <Skeleton className="jm-skeleton--progress" /> : gifts?.required ? (
        <div className="jm-progress">
          <div className="jm-progress-label"><span>Purchased</span><strong>{progress}%</strong></div>
          <progress value={gifts.purchased} max={gifts.required} aria-label="Gift purchase progress"
            aria-valuetext={gifts.purchased + " of " + gifts.required + " required gifts purchased"} />
        </div>
      ) : (
        <p className="jm-muted">{gifts ? "No gifts to prepare for upcoming events." : "Gift totals are currently unavailable."}</p>
      )}
    </Card>
  );
}
