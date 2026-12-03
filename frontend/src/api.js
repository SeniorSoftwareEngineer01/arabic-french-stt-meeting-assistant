import axios from "axios";

// API calls always target the real backend at http://127.0.0.1:8000, as
// required by the spec. The Vite dev-server "/api" proxy can stay for dev
// convenience, but the axios baseURL must point at the backend directly so
// production builds (vite build / preview) work without a proxy.
const API_BASE = "http://127.0.0.1:8000";

const api = axios.create({
  baseURL: API_BASE,
  headers: {
    "Content-Type": "application/json",
  },
});

/** Create a new meeting. */
export async function createMeeting(title) {
  const { data } = await api.post("/meetings", { title });
  return data;
}

/** List all meetings. */
export async function getMeetings() {
  const { data } = await api.get("/meetings");
  return data;
}

/** Get a single meeting by id. */
export async function getMeeting(id) {
  const { data } = await api.get(`/meetings/${id}`);
  return data;
}

/** Patch fields on an existing meeting. */
export async function updateMeeting(id, patch) {
  const { data } = await api.put(`/meetings/${id}`, patch);
  return data;
}

/**
 * Upload an audio file to transcribe a meeting.
 * Sends multipart/form-data (file + optional language).
 */
export async function transcribeMeeting(id, file, language) {
  const formData = new FormData();
  formData.append("file", file);
  if (language) {
    formData.append("language", language);
  }
  const { data } = await api.post(`/meetings/${id}/transcribe`, formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

/** Summarize a meeting's stored transcript. */
export async function summarizeMeeting(id, language) {
  const { data } = await api.post(`/meetings/${id}/summarize`, {
    language,
  });
  return data;
}
