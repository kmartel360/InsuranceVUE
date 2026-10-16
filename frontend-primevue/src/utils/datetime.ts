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

const DATE_ONLY_RE = /^\d{4}-\d{2}-\d{2}$/;

/** Format a date-only or date-time ISO string as e.g. "Oct 16, 2026". */
export function fmtDate(val: string | null | undefined): string {
  if (!val) return "—";
  if (DATE_ONLY_RE.test(val)) {
    // Pure calendar date — no UTC instant to convert, display as-is.
    const d = new Date(val + "T00:00:00");
    if (isNaN(d.getTime())) return "—";
    return d.toLocaleDateString("en-CA", { year: "numeric", month: "short", day: "numeric" });
  }
  const d = new Date(val);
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
  const d = new Date(val);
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
  const d = new Date(val);
  if (isNaN(d.getTime())) return "—";
  return d.toLocaleDateString("en-CA", { timeZone: appTimezone });
}
