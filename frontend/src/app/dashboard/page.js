import Link from "next/link";
import { modules } from "@/lib/modules";

export default function DashboardHome() {
  return (
    <div>
      <h1 className="text-3xl font-bold">Your dashboard</h1>
      <p className="mt-1 text-muted">Open a feature to get started.</p>
      <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {modules.map((m) => (
          <Link key={m.id} href={`/dashboard/${m.id}`} className="rounded-2xl bg-surface p-5 hover:outline hover:outline-primary">
            <h2 className="text-lg font-bold">{m.title}</h2>
            <p className="mt-1 text-sm text-muted">{m.desc}</p>
          </Link>
        ))}
      </div>
    </div>
  );
}