"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEventAccess } from "./useEvents";
import { workspaceRequest } from "@/services/workspace";

export function useWorkspaceQuery(key, path, options = {}) {
  const { ready } = useEventAccess();
  return useQuery({
    ...options, queryKey: key, enabled: ready && Boolean(path) && options.enabled !== false,
    queryFn: ({ signal }) => workspaceRequest(path, { signal }),
  });
}

export function useWorkspaceMutation(change, keys) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: change,
    onSuccess: () => Promise.all((keys.some(([scope]) => scope === "dashboard") ? keys : [...keys, ["dashboard"]]).map((key) =>
      client.invalidateQueries({ queryKey: key }))),
  });
}
