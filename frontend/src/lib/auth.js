export const localDemoEnabled = process.env.NODE_ENV === "development"
  && process.env.NEXT_PUBLIC_LOCAL_WORKSPACE === "true";

const KEY = "jashn_mate_user";

export function getUser() {
  if (!localDemoEnabled || typeof window === "undefined") return null;
  try {
    return JSON.parse(localStorage.getItem(KEY));
  } catch {
    return null;
  }
}

function validate(email, password) {
  if (!email || !email.includes("@")) return "Enter a valid email address.";
  if (!password || password.length < 6) return "Use a password with at least 6 characters.";
  return null;
}

// Demo only: any valid email and password works. Replace with Cognito later.
export function signIn(email, password) {
  if (!localDemoEnabled) return { ok: false, error: "Development sign-in is disabled." };
  const error = validate(email, password);
  if (error) return { ok: false, error };
  const user = { name: email.split("@")[0], email };
  localStorage.setItem(KEY, JSON.stringify(user));
  return { ok: true, user };
}

export function signUp(name, email, password) {
  if (!localDemoEnabled) return { ok: false, error: "Development sign-in is disabled." };
  if (!name) return { ok: false, error: "Enter your name." };
  const error = validate(email, password);
  if (error) return { ok: false, error };
  const user = { name, email };
  localStorage.setItem(KEY, JSON.stringify(user));
  return { ok: true, user };
}

export function signOut() {
  localStorage.removeItem(KEY);
}