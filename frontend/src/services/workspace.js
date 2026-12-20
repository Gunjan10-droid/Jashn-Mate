import { apiRequest } from "@/lib/api";
import { getUser, localDemoEnabled } from "@/lib/auth";
import { getConnectedSession, refreshConnection } from "@/lib/event-session";

export const localWorkspaceEnabled = localDemoEnabled;

export async function workspaceRequest(path, options = {}) {
  if (localWorkspaceEnabled && !getConnectedSession()) {
    const owner = getUser()?.email;
    if (owner) {
      const { localWorkspaceRequest } = await import("./local-workspace");
      return localWorkspaceRequest(owner, path, options);
    }
  }
  try {
    return (await apiRequest(path, options)).data;
  } catch (error) {
    if (error.status !== 401 || !await refreshConnection()) throw error;
    return (await apiRequest(path, options)).data;
  }
}
