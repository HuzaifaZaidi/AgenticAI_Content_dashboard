let token = "";
let sessionResetHandler = () => {};

export function setSessionResetHandler(handler) {
  sessionResetHandler = handler;
}

export async function createSession() {
  const response = await fetch("/api/session", { method: "POST" });
  if (!response.ok) throw new Error("Could not start a session.");
  token = (await response.json()).token;
  return token;
}

async function rawRequest(
  path,
  { method = "GET", body, retry = true } = {}
) {
  const headers = { Accept: "application/json" };
  if (token) headers["X-Session-Token"] = token;
  if (body !== undefined) headers["Content-Type"] = "application/json";

  const response = await fetch(path, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });

  if (response.status === 401 && retry) {
    await createSession();
    sessionResetHandler();
    return rawRequest(path, { method, body, retry: false });
  }

  if (!response.ok) {
    let message = "Request failed.";
    try {
      const data = await response.json();
      message = data?.error?.message || message;
    } catch {
      // Keep the readable fallback for non-JSON failures.
    }
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }

  return response;
}

async function request(path, options) {
  const response = await rawRequest(path, options);
  const type = response.headers.get("content-type") || "";
  return type.includes("application/json") ? response.json() : response;
}

export const api = {
  createSession,
  catalog: () => request("/api/catalog"),
  reload: () => request("/api/reload", { method: "POST" }),
  tracks: (id) => request(`/api/courses/${id}/tracks`),
  modules: (id) => request(`/api/tracks/${id}/modules`),
  chapters: (id) => request(`/api/modules/${id}/chapters`),
  lessons: (id) => request(`/api/chapters/${id}/lessons`),
  journeys: (id) => request(`/api/tracks/${id}/journeys`),
  lesson: (id) => request(`/api/lessons/${id}`),
  getConfig: () => request("/api/session/config"),
  saveConfig: (payload) =>
    request("/api/session/config", { method: "PUT", body: payload }),
  generate: (payload) =>
    request("/api/session/generations", { method: "POST", body: payload }),
  job: (id) => request(`/api/jobs/${id}`),
  history: () => request("/api/history"),
  download: (path) => request(path),
  exportQuiz: (id, acceptedIndices, format = "xlsx") =>
    rawRequest(
      `/api/jobs/${id}/quiz/export${format === "json" ? "/json" : ""}`,
      {
        method: "POST",
        body: { accepted_indices: acceptedIndices },
      }
    ),
};
