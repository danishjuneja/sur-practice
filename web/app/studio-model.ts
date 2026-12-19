export type Song = { id: string; title: string; duration: number; source: string };
export type Passage = [start: number, end: number];
export type Candidate = { start: number; end: number };
export type Cue = {
  title: string; detail: string; kind: string; start: number; end: number;
  context?: Passage; mode?: string; progress?: string;
  cue_id?: string; drill_id?: string; progress_id?: string;
};
export type Attempt = {
  id: string;
  cue: Cue;
  report: { status?: string; candidates?: Candidate[]; median_cents?: number };
  shift: number;
  practice: Passage;
  referenceSa?: string;
  learnerSa?: string;
  progress?: string;
};
export type SongDetail = { song: Song; contour: (number | null)[]; attempts: Attempt[] };
export type Settings = { shift: string; referenceSa: string; learnerSa: string; agents: boolean };

export function stamp(seconds: number) {
  const whole = Math.max(0, Math.floor(seconds));
  return Math.floor(whole / 60) + ":" + String(whole % 60).padStart(2, "0");
}

export function nextPassage(song: Song, item?: Attempt): Passage {
  if (item?.cue.kind === "uncertain") return item.practice;
  return item?.cue.context ?? item?.practice ?? [0, song.duration];
}

export async function api<T>(path: string, body?: FormData): Promise<T> {
  const response = await fetch(path, body ? { method: "POST", body } : { cache: "no-store" });
  const data = await response.json().catch(() => null);
  if (!response.ok || data === null) {
    throw new Error(data?.error ?? "Request failed (" + response.status + "). Please retry.");
  }
  return data;
}

export function message(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong. Please retry.";
}
