export const cognitoConfigured = Boolean(process.env.NEXT_PUBLIC_COGNITO_DOMAIN
  && process.env.NEXT_PUBLIC_COGNITO_CLIENT_ID);
export const sessionEvent = "jashn-mate-session-change";
let connectedUser;
let refresh;

export function getConnectedSession() {
  return connectedUser ? { user: connectedUser } : null;
}

export function refreshConnection() {
  refresh ??= fetch("/api/session", { cache: "no-store" }).then(async (response) => {
    if (!response.ok) throw new Error("Could not check your session.");
    const { user } = await response.json();
    if (JSON.stringify(connectedUser) !== JSON.stringify(user)) {
      connectedUser = user;
      window.dispatchEvent(new Event(sessionEvent));
    }
    return user;
  }).finally(() => { refresh = null; });
  return refresh;
}

export async function endConnection() {
  const response = await fetch("/api/session", { method: "DELETE" });
  if (!response.ok) throw new Error("Could not sign out.");
  connectedUser = null;
  const { location } = await response.json();
  window.location.replace(location);
}
