// API base URL - use environment variable or default to relative paths
export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || ''

// Helper to construct full API URLs
export const getApiUrl = (path: string): string => {
  // Remove leading slash if present in path
  const cleanPath = path.startsWith('/') ? path.slice(1) : path
  
  // If API_BASE_URL is set, use it; otherwise use relative path
  return API_BASE_URL ? `${API_BASE_URL}/${cleanPath}` : `/${cleanPath}`
}
