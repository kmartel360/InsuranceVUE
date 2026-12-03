export interface RecentClientRecord {
  customer_code: string;
  name: string;
  city?: string;
  province?: string;
}

const STORAGE_KEY = "icm_recent_clients";
const MAX_ENTRIES = 10;

export function removeRecentClient(customerCode: string): void {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    const list: RecentClientRecord[] = raw ? JSON.parse(raw) : [];
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify(list.filter((record) => record.customer_code !== customerCode)),
    );
  } catch {
    // ignore localStorage errors
  }
}

export function clearRecentClients(): void {
  try {
    localStorage.removeItem(STORAGE_KEY);
  } catch {
    // ignore localStorage errors
  }
}

export function saveRecentClient(rec: RecentClientRecord): void {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    const list: RecentClientRecord[] = raw ? JSON.parse(raw) : [];
    const filtered = list.filter((r) => r.customer_code !== rec.customer_code);
    filtered.unshift(rec);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(filtered.slice(0, MAX_ENTRIES)));
  } catch {
    // ignore localStorage errors
  }
}

export function getRecentClients(): RecentClientRecord[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : [];
  } catch {
    return [];
  }
}
