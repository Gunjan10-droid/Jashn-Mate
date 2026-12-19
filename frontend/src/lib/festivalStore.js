import { getUser } from "@/lib/auth";

const keyFor = (email) => `festisync_plans_${email}`;

export async function listPlans() {
  const u = await getUser();
  if (!u) return [];
  try {
    return JSON.parse(localStorage.getItem(keyFor(u.email))) || [];
  } catch {
    return [];
  }
}

export async function savePlan(plan) {
  const u = await getUser();
  if (!u) return;
  const all = await listPlans();
  localStorage.setItem(keyFor(u.email), JSON.stringify([...all, plan]));
}

export async function deletePlan(id) {
  const u = await getUser();
  if (!u) return;
  const all = await listPlans();
  localStorage.setItem(keyFor(u.email), JSON.stringify(all.filter((p) => p.id !== id)));
}