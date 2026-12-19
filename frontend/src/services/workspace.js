import { apiRequest } from "@/lib/api";
import { getUser } from "@/lib/auth";
import { getConnectedSession } from "@/lib/event-session";

export const localWorkspaceEnabled = process.env.NODE_ENV === "development"
  && process.env.NEXT_PUBLIC_LOCAL_WORKSPACE === "true";

export async function workspaceRequest(path, options = {}) {
  const session = getConnectedSession();
  if (localWorkspaceEnabled && !session) {
    const owner = getUser()?.email;
    if (owner) {
      const { localWorkspaceRequest } = await import("./local-workspace");
      return localWorkspaceRequest(owner, path, options);
    }
  }
  const response = await apiRequest(path, { ...options, accessToken: session?.accessToken });
  return response.data;
}
