"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useDashboardUser } from "@/components/layout/DashboardSession";
import { apiConfigured } from "@/lib/api";
import { localWorkspaceEnabled } from "@/services/workspace";
import { listEvents, readEvent } from "@/services/events.service";

export function useEventAccess() {
  const user = useDashboardUser();
  const connected = Boolean(user?.sub);
  const local = localWorkspaceEnabled && Boolean(user?.email) && !connected;
  return { apiConfigured, connected, local, ready: local || (apiConfigured && connected) };
}

export function useEvents() {
  const { ready } = useEventAccess();
  return useQuery({ queryKey: ["events"], enabled: ready, queryFn: ({ signal }) => listEvents(signal) });
}

export function useEvent(id) {
  const { ready } = useEventAccess();
  return useQuery({
    queryKey: ["events", id], enabled: ready && Boolean(id),
    queryFn: ({ signal }) => readEvent(id, signal),
  });
}

export function useEventMutation(mutationFn) {
  const client = useQueryClient();
  return useMutation({
    mutationFn,
    onSuccess: async (event) => {
      if (event?.version) client.setQueryData(["events", event.id], event);
      await Promise.all([
        client.invalidateQueries({ queryKey: ["events"] }),
        client.invalidateQueries({ queryKey: ["dashboard"] }),
        client.invalidateQueries({ queryKey: ["calendar"] }),
        client.invalidateQueries({ queryKey: ["gifts"] }),
        client.invalidateQueries({ queryKey: ["reminders"] }),
        client.invalidateQueries({ queryKey: ["notifications"] }),
      ]);
    },
  });
}
