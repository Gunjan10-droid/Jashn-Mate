import { ArrowRight, Plus } from "lucide-react";
import Button from "@/components/ui/Button";
import FestiveParticles from "@/components/animations/FestiveParticles";
import { dashboardLinks } from "@/lib/dashboard-navigation";
import { formatDate } from "@/lib/dashboard-dates";

export default function WelcomeBanner({ name, festival }) {
  return (
    <section className="jm-welcome" aria-labelledby="jm-welcome-title">
      <FestiveParticles />
      <div className="jm-welcome-copy">
        <h1 id="jm-welcome-title">{name ? "Welcome, " + name : "Welcome to Jashn-Mate"}</h1>
        <p>
          {festival
            ? <><strong>{festival.name}</strong> is up next on <time dateTime={festival.date}>{formatDate(festival.date)}</time>.</>
            : "Keep your celebrations, plans, and gifts in view."}
        </p>
        <div className="jm-welcome-actions">
          <Button href={dashboardLinks.festival.href} variant="primary">
            Plan a celebration <ArrowRight aria-hidden="true" />
          </Button>
          <Button variant="on-dark" href="/dashboard/events/create">
            <Plus aria-hidden="true" /> Create event
          </Button>
        </div>
      </div>
    </section>
  );
}
