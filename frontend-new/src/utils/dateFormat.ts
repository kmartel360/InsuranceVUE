/**
 * Format a date string to local date display without timezone shifts
 * @param dateStr - Date string in YYYY-MM-DD format
 * @returns Formatted date string
 */
export function formatDate(dateStr: string | null | undefined): string {
  if (!dateStr) return ''
  // Parse as local date to avoid timezone shifts
  // Split by 'T' first to handle both date-only and datetime formats
  const datePart = dateStr.split('T')[0]
  if (!datePart) return ''
  const [year, month, day] = datePart.split('-')
  const date = new Date(Number(year), Number(month) - 1, Number(day))
  return date.toLocaleDateString()
}

/**
 * Format a datetime string to local datetime display without timezone shifts
 * @param dateStr - Datetime string
 * @returns Formatted datetime string
 */
export function formatDateTime(dateStr: string | null | undefined): string {
  if (!dateStr) return ''
  const datePart = dateStr.split('T')[0]
  if (!datePart) return ''
  const [year, month, day] = datePart.split('-')
  const date = new Date(dateStr)
  const localDate = new Date(Number(year), Number(month) - 1, Number(day))
  const time = date.toLocaleTimeString()
  return `${localDate.toLocaleDateString()} ${time}`
}
