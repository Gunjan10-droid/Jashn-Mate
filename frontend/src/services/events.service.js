import { workspaceRequest } from "@/services/workspace";

const eventPath = (id) => "/events/" + encodeURIComponent(id);

const request = workspaceRequest;

export const listEvents = (signal) => request("/events", { signal });
export const readEvent = (id, signal) => request(eventPath(id), { signal });
export const createEvent = (body) => request("/events", { method: "POST", body });
export const editEvent = (id, body) => request(eventPath(id), { method: "PATCH", body });
export const editPlan = (id, body) => request(eventPath(id) + "/plan", { method: "PATCH", body });
export const removeEvent = (id, version) => request(eventPath(id), {
  method: "DELETE", headers: { "If-Match": String(version) },
});
export const startExtraction = (body, signal) => request("/events/extract", { method: "POST", body, signal });
export const readExtraction = (id, signal) => request("/events/extract/" + encodeURIComponent(id), { signal });

export const cancelExtraction = (id) => request("/events/extract/" + encodeURIComponent(id), { method: "DELETE" });

const invitationExtensions = {
  jpg: "image/jpeg", jpeg: "image/jpeg", png: "image/png", pdf: "application/pdf",
  webm: "audio/webm", ogg: "audio/ogg", wav: "audio/wav", mp3: "audio/mpeg",
  mp4: "audio/mp4", m4a: "audio/m4a",
};

export function invitationContentType(file) {
  const declared = file.type.split(";")[0].trim().toLowerCase();
  if (declared && declared !== "application/octet-stream") return declared;
  return invitationExtensions[file.name?.split(".").pop()?.toLowerCase()] || "";
}

export async function uploadInvitation(sourceType, file, signal) {
  const upload = await request("/uploads/presign", {
    method: "POST", body: { sourceType, contentType: invitationContentType(file), size: file.size }, signal,
  });
  const form = new FormData();
  for (const [name, value] of Object.entries(upload.fields)) form.append(name, value);
  form.append("file", file);
  const deadline = AbortSignal.timeout(90_000);
  const result = await fetch(upload.url, {
    method: "POST", body: form, credentials: "omit", redirect: "error",
    signal: signal ? AbortSignal.any([signal, deadline]) : deadline,
  });
  if (!result.ok) {
    throw new Error(result.status === 403
      ? "The upload authorization expired or was rejected. Select the file again to get a new upload."
      : "The upload failed. Select your file and try again.");
  }
  return upload.id;
}
