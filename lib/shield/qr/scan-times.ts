/** How long one finished scan took, in milliseconds. Holds nothing about the person. */
export interface ScanTimes {
  source: "camera" | "video" | "pictures"
  /** From the click until the camera gave a picture. Includes the permission question. */
  cameraReadyMs: number
  /** From the first picture until the first code was read: mostly time to hold the codes up. */
  firstCodeMs: number
  /** From the first code until the last. */
  scanMs: number
  codes: number
  attempts: number
  duplicates: number
  rejected: number
  /** Computing time to look for a code in one picture. */
  decodeMedianMs: number
}

const COLUMNS: readonly [string, (times: ScanTimes) => string][] = [
  ["source", (t) => t.source],
  ["camera_ready_ms", (t) => t.cameraReadyMs.toFixed(1)],
  ["first_code_ms", (t) => t.firstCodeMs.toFixed(1)],
  ["scan_ms", (t) => t.scanMs.toFixed(1)],
  ["codes", (t) => String(t.codes)],
  ["attempts", (t) => String(t.attempts)],
  ["duplicates", (t) => String(t.duplicates)],
  ["rejected", (t) => String(t.rejected)],
  ["decode_median_ms", (t) => t.decodeMedianMs.toFixed(2)],
]

export function scanTimesToCsv(all: readonly ScanTimes[]): string {
  const lines = all.map((times) => COLUMNS.map(([, value]) => value(times)).join(","))
  return `${[COLUMNS.map(([name]) => name).join(","), ...lines].join("\n")}\n`
}
