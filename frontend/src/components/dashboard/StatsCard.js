import AnimatedCounter from "@/components/animations/AnimatedCounter";
import Skeleton from "@/components/ui/Skeleton";

export default function StatsCard({ label, value, description, icon: Icon, loading }) {
  return (
    <div className="jm-stat">
      <dt>{Icon && <Icon aria-hidden="true" />}{label}</dt>
      <dd className="jm-stat-value">
        {loading ? <Skeleton className="jm-skeleton--value" />
          : value == null ? <><span aria-hidden="true">—</span><span className="jm-sr-only">Unavailable</span></>
          : <AnimatedCounter value={value} />}
      </dd>
      {description && <dd className="jm-stat-note">{description}</dd>}
    </div>
  );
}
