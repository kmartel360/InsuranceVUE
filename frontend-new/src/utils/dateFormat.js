/**
 * Format a date string to local date display without timezone shifts
 * @param {string} dateStr - Date string in YYYY-MM-DD format
 * @returns {string} Formatted date string
 */
export function formatDate(dateStr) {
  if (!dateStr) return ''
  // Parse as local date to avoid timezone shifts
  // Split by 'T' first to handle both date-only and datetime formats
  const [year, month, day] = dateStr.split('T')[0].split('-')
  const date = new Date(year, month - 1, day)
  return date.toLocaleDateString()
}

/**
 * Format a datetime string to local datetime display without timezone shifts
 * @param {string} dateStr - Datetime string
 * @returns {string} Formatted datetime string
 */
export function formatDateTime(dateStr) {
  if (!dateStr) return ''
  const [year, month, day] = dateStr.split('T')[0].split('-')
  const date = new Date(dateStr)
  const localDate = new Date(year, month - 1, day)
  const time = date.toLocaleTimeString()
  return `${localDate.toLocaleDateString()} ${time}`
}
