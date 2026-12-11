import type { Engines, JobSnapshot, LibraryEntry, MetadataInput, ScorePayload } from "./types";

async function readError(response: Response): Promise<string> {
  try {
    const body = await response.json();
    if (typeof body.detail === "string") return body.detail;
  } catch {
    /* el cuerpo no era JSON */
  }
  return "No se pudo completar la operación.";
}

async function json<T>(response: Response): Promise<T> {
  if (!response.ok) throw new Error(await readError(response));
  return response.json() as Promise<T>;
}

export function getLibrary(): Promise<LibraryEntry[]> {
  return fetch("/api/library").then((response) => json<LibraryEntry[]>(response));
}

export function openLibrary(id: string): Promise<JobSnapshot> {
  return fetch(`/api/library/${id}/open`, { method: "POST" }).then((response) =>
    json<JobSnapshot>(response),
  );
}

export function getEngines(): Promise<Engines> {
  return fetch("/api/engines").then((response) => json<Engines>(response));
}

export function uploadPdf(file: File, engine: string): Promise<JobSnapshot> {
  const body = new FormData();
  body.set("file", file);
  body.set("engine", engine);
  return fetch("/api/jobs", { method: "POST", body }).then((response) => json<JobSnapshot>(response));
}

export function getJob(id: string): Promise<JobSnapshot> {
  return fetch(`/api/jobs/${id}`).then((response) => json<JobSnapshot>(response));
}

export function getScore(id: string): Promise<ScorePayload> {
  return fetch(`/api/jobs/${id}/score`).then((response) => json<ScorePayload>(response));
}

export function updateMetadata(id: string, input: MetadataInput): Promise<ScorePayload> {
  return fetch(`/api/jobs/${id}/metadata`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  }).then((response) => json<ScorePayload>(response));
}
