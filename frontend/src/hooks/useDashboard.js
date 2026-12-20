"use client";

import { useQuery } from "@tanstack/react-query";
import { useEventAccess } from "./useEvents";
import { getDashboard } from "@/services/dashboard.service";

export default function useDashboard() {
  const { ready } = useEventAccess();
  return useQuery({ queryKey: ["dashboard"], queryFn: ({ signal }) => getDashboard({ signal }), enabled: ready, refetchOnWindowFocus: true });
}
