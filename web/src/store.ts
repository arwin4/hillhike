// Settings remembered in this browser. Storage can be off (site data blocked, some private
// modes), and then even reading it throws: reads give null, writes are dropped, the app works.
export function recall(key: string): string | null {
  try { return localStorage.getItem(key); } catch { return null; }
}
/** false when the value could not be kept (storage off or full) */
export function remember(key: string, value: string | null): boolean {
  try { if (value === null) localStorage.removeItem(key); else localStorage.setItem(key, value); return true; } catch { return false; }
}
