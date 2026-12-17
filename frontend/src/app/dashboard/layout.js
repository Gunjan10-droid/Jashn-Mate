"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { getUser, signOut } from "@/lib/auth";
import { modules } from "@/lib/modules";

export default function DashboardLayout({ children }) {
  const router = useRouter();
  const pathname = usePathname();
  const [user, setUser] = useState(null);

  useEffect(() => {
    const u = getUser();
    if (!u) router.replace("/login");
    else setUser(u);
  }, [router]);

  if (!user) return null;

  const link = (href, label) => (
    <Link
      key={href}
      href={href}
      className={`whitespace-nowrap rounded-lg px-3 py-2 ${pathname === href ? "bg-primary" : "hover:bg-bg"}`}
    >
      {label}
    </Link>
  );

  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      <aside className="border-b border-muted/30 bg-surface p-4 md:w-64 md:border-b-0 md:border-r">
        <Link href="/dashboard" className="mb-4 block text-xl font-bold">Jashn Mate</Link>
        <nav className="flex gap-1 overflow-x-auto md:flex-col">
          {link("/dashboard", "Dashboard")}
          {modules.map((m) => link(`/dashboard/${m.id}`, m.title))}
        </nav>
        <div className="mt-4 text-sm text-muted">
          {user.name}{" "}
          <button className="underline" onClick={() => { signOut(); router.push("/"); }}>Sign out</button>
        </div>
      </aside>
      <main className="flex-1 p-6 md:p-10">{children}</main>
    </div>
  );
}