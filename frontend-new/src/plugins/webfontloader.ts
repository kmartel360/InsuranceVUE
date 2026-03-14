/**
 * plugins/webfontloader.ts
 *
 * Loads Inter variable font from rsms.me for fractional weights and optical sizing.
 * https://rsms.me/inter/
 */
export async function loadFonts(): Promise<void> {
  if (typeof document === 'undefined') return

  // Inject Inter variable font stylesheet (InterVar)
  const id = 'inter-var-font'
  if (!document.getElementById(id)) {
    const link = document.createElement('link')
    link.id = id
    link.rel = 'stylesheet'
    link.href = 'https://rsms.me/inter/inter.css'
    document.head.appendChild(link)
  }
}

export default function (): void {
  loadFonts()
}
