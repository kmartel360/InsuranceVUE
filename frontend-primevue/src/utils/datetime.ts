/**
 * App-wide timezone-aware date/time formatting.
 *
 * The brokerage's display timezone is admin-configurable via
 * System Settings → System → Timezone (`system.timezone`, default
 * "America/Toronto") and is fetched once per session (see loadAppTimezone()
 * called from the auth store on login/session-restore).
 *
 * Pure calendar dates (e.g. policy effective dates, "YYYY-MM-DD" with no time
 * component) are displayed as-is — they aren't a UTC instant, so there's
 * nothing to convert. Timestamps (createdAt, activity due times, audit
 * entries, etc.) are real UTC instants and are converted to the configured
 * timezone so every user sees the same wall-clock time regardless of their
 * own device/browser timezone.
 */
import { systemSettingsApi } from "@/services/systemSettingsApi";

/** Current app display timezone (IANA name). Safe default until loaded. */
export let appTimezone = "America/Toronto";

let loaded = false;

/** Fetch the configured timezone once per session. Safe to call multiple times. */
export async function loadAppTimezone(): Promise<void> {
  if (loaded) return;
  try {
    appTimezone = await systemSettingsApi.getTimezone();
    loaded = true;
  } catch {
    // Keep the default — non-fatal, formatting just falls back silently.
  }
}

/** Update the cached display timezone immediately (e.g., after saving System Settings). */
export function setAppTimezone(timezone: string): void {
  const cleaned = timezone.trim();
  if (cleaned) {
    appTimezone = cleaned;
    loaded = true;
  }
}

const DATE_ONLY_RE = /^\d{4}-\d{2}-\d{2}$/;
const HAS_TZ_RE = /(?:[zZ]|[+-]\d{2}:?\d{2})$/;
const NAIVE_DATETIME_RE = /^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}/;

/**
 * Parse a backend ISO timestamp as a UTC instant.
 *
 * Legacy/SQLAlchemy naive UTC strings (e.g. "2026-12-02T20:15:00" without "Z")
 * would otherwise be interpreted as browser-local time by `new Date()`.
 */
function parseUtcInstant(val: string): Date {
  const trimmed = val.trim();
  if (NAIVE_DATETIME_RE.test(trimmed) && !HAS_TZ_RE.test(trimmed)) {
    return new Date(`${trimmed.replace(" ", "T")}Z`);
  }
  return new Date(trimmed);
}

/** Format a date-only or date-time ISO string as e.g. "Oct 16, 2026". */
export function fmtDate(val: string | null | undefined): string {
  if (!val) return "—";
  if (DATE_ONLY_RE.test(val)) {
    // Pure calendar date — no UTC instant to convert, display as-is.
    const d = new Date(val + "T00:00:00");
    if (isNaN(d.getTime())) return "—";
    return d.toLocaleDateString("en-CA", { year: "numeric", month: "short", day: "numeric" });
  }
  const d = parseUtcInstant(val);
  if (isNaN(d.getTime())) return "—";
  return d.toLocaleDateString("en-CA", {
    timeZone: appTimezone,
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

/** Format a date-time ISO string (a real UTC instant) as e.g. "Oct 16, 2026, 2:30 p.m." in the app timezone. */
export function fmtDateTime(val: string | null | undefined): string {
  if (!val) return "—";
  const d = parseUtcInstant(val);
  if (isNaN(d.getTime())) return "—";
  return d.toLocaleString("en-CA", {
    timeZone: appTimezone,
    dateStyle: "medium",
    timeStyle: "short",
  });
}

/** Compact "YYYY-MM-DD" style date, for admin/table contexts that prefer it over the long form. */
export function fmtDateShort(val: string | null | undefined): string {
  if (!val) return "—";
  if (DATE_ONLY_RE.test(val)) {
    const d = new Date(val + "T00:00:00");
    if (isNaN(d.getTime())) return "—";
    return d.toLocaleDateString("en-CA");
  }
  const d = parseUtcInstant(val);
  if (isNaN(d.getTime())) return "—";
  return d.toLocaleDateString("en-CA", { timeZone: appTimezone });
}
