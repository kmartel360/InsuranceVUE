interface SnapshotDifference {
  before: unknown;
  after: unknown;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function structuredNotes(value: unknown): unknown {
  if (typeof value !== "string" || !value.trim().startsWith("{")) return value;
  try {
    const parsed: unknown = JSON.parse(value);
    return isRecord(parsed) ? parsed : value;
  } catch {
    return value;
  }
}

export function snapshotChanges(before: unknown, after: unknown): SnapshotDifference | null {
  if (Object.is(before, after)) return null;
  if ((before ?? null) === null && (after ?? null) === null) return null;
  if (Array.isArray(before) && Array.isArray(after)) {
    const records = [...before, ...after];
    const identity = ["vehicle_key", "location_id", "member_id", "coverage_code", "id"].find(
      (key) =>
        records.length > 0 &&
        records.every((record) => isRecord(record) && record[key] != null) &&
        [before, after].every((rows) => new Set(rows.map((row) => row[key])).size === rows.length),
    );
    const pairs: [unknown, unknown][] = identity
      ? [...new Set(records.map((record) => record[identity]))].map((key) => [
          before.find((record) => record[identity] === key),
          after.find((record) => record[identity] === key),
        ])
      : Array.from({ length: Math.max(before.length, after.length) }, (_, index) => [
          before[index],
          after[index],
        ]);
    const previous: unknown[] = [];
    const current: unknown[] = [];
    for (const [oldValue, newValue] of pairs) {
      const difference = snapshotChanges(oldValue, newValue);
      if (!difference) continue;
      previous.push(
        identity && isRecord(difference.before) && isRecord(oldValue)
          ? { [identity]: oldValue[identity], ...difference.before }
          : difference.before,
      );
      current.push(
        identity && isRecord(difference.after) && isRecord(newValue)
          ? { [identity]: newValue[identity], ...difference.after }
          : difference.after,
      );
    }
    return previous.length ? { before: previous, after: current } : null;
  }
  if (isRecord(before) && isRecord(after)) {
    const previous: Record<string, unknown> = {};
    const current: Record<string, unknown> = {};
    for (const key of new Set([...Object.keys(before), ...Object.keys(after)])) {
      const difference = snapshotChanges(
        key === "notes" ? structuredNotes(before[key]) : before[key],
        key === "notes" ? structuredNotes(after[key]) : after[key],
      );
      if (!difference) continue;
      previous[key] = difference.before;
      current[key] = difference.after;
    }
    return Object.keys(previous).length ? { before: previous, after: current } : null;
  }
  return { before: before ?? null, after: after ?? null };
}
