import DashboardSession from "@/components/layout/DashboardSession";
import DashboardShell from "@/components/layout/DashboardShell";
import "./winter.css";
import "./festive.css";

export const metadata = {
  title: { default: "Dashboard | Jashn-Mate", template: "%s | Jashn-Mate" },
  description: "Plan celebrations and keep events, gifts, and reminders in view.",
};

export default function DashboardLayout({ children }) {
  return (
    <DashboardSession>
      <DashboardShell>
        <main id="dashboard-content" className="jm-main" tabIndex={-1}>
          {children}
        </main>
      </DashboardShell>
    </DashboardSession>
  );
}
