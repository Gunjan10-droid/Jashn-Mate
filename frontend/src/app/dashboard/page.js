import DashboardOverview from "@/components/dashboard/DashboardOverview";
import QuickActions from "@/components/dashboard/QuickActions";
import WorkflowDiagram from "@/components/dashboard/WorkflowDiagram";

export default function DashboardHome() {
  return <DashboardOverview quickActions={<QuickActions />} workflow={<WorkflowDiagram />} />;
}
