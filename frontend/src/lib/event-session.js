const sessionKey = "jashn_mate_connected_session";
const pendingKey = "jashn_mate_oauth_pending";
const clientId = process.env.NEXT_PUBLIC_COGNITO_CLIENT_ID?.trim();

function providerOrigin() {
  try {
    const url = new URL(process.env.NEXT_PUBLIC_COGNITO_DOMAIN);
    return url.protocol === "https:" && !url.username && !url.password
      && url.pathname === "/" && !url.search && !url.hash ? url.origin : null;
  } catch {
    return null;
  }
}

const origin = providerOrigin();
export const cognitoConfigured = Boolean(origin && clientId);

export function getConnectedSession() {
  if (!cognitoConfigured || typeof window === "undefined") return null;
  try {
    const saved = JSON.parse(sessionStorage.getItem(sessionKey));
    return saved?.provider === origin && saved.clientId === clientId
      && saved.expiresAt > Date.now() + 5000 ? saved : null;
  } catch {
    return null;
  }
}

function callbackUrl() {
  return new URL("/login/connect", window.location.origin).href;
}

function base64url(bytes) {
  return btoa(String.fromCharCode(...bytes)).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/, "");
}

export async function beginConnection() {
  if (!cognitoConfigured) throw new Error("Cognito sign-in is not configured.");
  const verifier = base64url(crypto.getRandomValues(new Uint8Array(32)));
  const state = base64url(crypto.getRandomValues(new Uint8Array(24)));
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier));
  sessionStorage.setItem(pendingKey, JSON.stringify({ verifier, state, createdAt: Date.now() }));
  const authorize = new URL("/oauth2/authorize", origin);
  authorize.search = new URLSearchParams({
    client_id: clientId, response_type: "code", redirect_uri: callbackUrl(),
    scope: "openid email profile", state, code_challenge_method: "S256",
    code_challenge: base64url(new Uint8Array(digest)),
  });
  window.location.assign(authorize);
}

export async function finishConnection(params) {
  const pending = JSON.parse(sessionStorage.getItem(pendingKey));
  sessionStorage.removeItem(pendingKey);
  const code = params.get("code");
  if (!cognitoConfigured || !code || !pending?.state || params.get("state") !== pending.state
    || Date.now() - pending.createdAt > 10 * 60_000) {
    throw new Error("This sign-in attempt expired or failed. Start again.");
  }

  const exchange = await fetch(new URL("/oauth2/token", origin), {
    method: "POST",
    body: new URLSearchParams({
      grant_type: "authorization_code", client_id: clientId, redirect_uri: callbackUrl(),
      code, code_verifier: pending.verifier,
    }),
    credentials: "omit",
    cache: "no-store",
    redirect: "error",
    signal: AbortSignal.timeout(10_000),
  });
  if (!exchange.ok) throw new Error("Cognito could not complete sign-in. Start again.");
  const { access_token: accessToken, expires_in: lifetime } = await exchange.json();
  if (typeof accessToken !== "string" || !Number.isFinite(lifetime) || lifetime <= 0) {
    throw new Error("Cognito returned an invalid session.");
  }

  const profileResponse = await fetch(new URL("/oauth2/userInfo", origin), {
    headers: { Authorization: "Bearer " + accessToken },
    credentials: "omit", cache: "no-store", redirect: "error", signal: AbortSignal.timeout(10_000),
  });
  if (!profileResponse.ok) throw new Error("Cognito could not load your account profile.");
  const profile = await profileResponse.json();
  if (typeof profile.sub !== "string" || typeof profile.email !== "string") {
    throw new Error("The Cognito app client must expose the account email address.");
  }
  sessionStorage.setItem(sessionKey, JSON.stringify({
    accessToken, expiresAt: Date.now() + lifetime * 1000, provider: origin, clientId,
    user: { sub: profile.sub, email: profile.email, name: typeof profile.name === "string" ? profile.name : "" },
  }));
}

export function endConnection() {
  const connected = getConnectedSession();
  sessionStorage.removeItem(sessionKey);
  sessionStorage.removeItem(pendingKey);
  if (!connected) return false;

  const logout = new URL("/logout", origin);
  logout.search = new URLSearchParams({ client_id: clientId, logout_uri: new URL("/", location.origin).href });
  location.assign(logout);
  return true;
}
