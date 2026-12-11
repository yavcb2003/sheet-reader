export type KeyInfo = {
  tonic: string;
  alter: number;
  mode: "major" | "minor";
  name: string;
};

export type ScoreMetadata = {
  bpm: number | null;
  bpmSuggested: number;
  bpmDetected: number | null;
  timeSignature: string | null;
  timeSignatureSuggested: string;
  timeSignatureDetected: string | null;
  key: KeyInfo | null;
  keyDetected: KeyInfo | null;
  keyName: string | null;
  anacrusisBeats: number | null;
  anacrusisDetected: boolean;
  missing: string[];
  warnings: string[];
};

export type MeasureSpan = {
  number: number;
  startSec: number | null;
  durationSec: number | null;
  ids: string[];
};

export type NoteLabel = {
  id: string;
  measure: number;
  part: number;
  solfege: string;
  letter: string;
  octave: number;
  midi: number;
};

export type NoteEvent = {
  midi: number;
  startSec: number;
  durationSec: number;
  measure: number;
};

export type ScorePayload = {
  title: string;
  musicxml: string;
  midiBase64: string;
  metadata: ScoreMetadata;
  measures: MeasureSpan[];
  notes: NoteLabel[];
  events: NoteEvent[];
};

export type JobSnapshot = {
  id: string;
  status: "queued" | "running" | "done" | "error";
  progress: number;
  message: string;
  error: string | null;
  engine: string | null;
  hasPdf: boolean;
  filename: string | null;
};

export type LibraryEntry = {
  id: string;
  filename: string;
  title: string;
  updated: string;
};

export type Engines = {
  audiveris: { available: boolean; path: string | null };
  oemer: { available: boolean };
  preferred: "audiveris" | "oemer" | null;
};

export type MetadataInput = {
  bpm: number | null;
  timeSignature: string | null;
  key: { tonic: string; alter: number; mode: "major" | "minor" } | null;
  anacrusisBeats: number | null;
};

export type NameMode = "off" | "solfege" | "letter";
export type PlayMode = "continuous" | "study";
