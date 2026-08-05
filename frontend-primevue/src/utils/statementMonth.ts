/** Convert a "YYYY-MM" statement-month string to a Date (first of that month), or null. */
export function statementMonthToDate(value: string | null | undefined): Date | null {
  if (!value) return null;
  const match = /^(\d{4})-(\d{2})/.exec(value);
  if (!match) return null;
  return new Date(Number(match[1]), Number(match[2]) - 1, 1);
}

/** Convert a Date back to a "YYYY-MM" statement-month string, or "" if null. */
export function dateToStatementMonth(date: Date | null): string {
  if (!date) return "";
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
}
