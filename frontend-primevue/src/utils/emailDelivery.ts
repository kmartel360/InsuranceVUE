import {
  canOpenOutlookClassic,
  isTauri,
  openExternalUrl,
  openNativeFile,
} from "@/utils/platform";

export type PreferredEmailMethod = "outlook_eml" | "outlook_web" | "mailto" | "smtp";

const PREF_STORAGE_KEY = "im_preferred_email_method";

export const PREFERRED_EMAIL_OPTIONS: Array<{
  value: PreferredEmailMethod;
  label: string;
  hint: string;
}> = [
  {
    value: "outlook_eml",
    label: "Outlook Draft (.eml)",
    hint: "Embeds branded HTML & PDF attachments directly into Classic Outlook",
  },
  {
    value: "outlook_web",
    label: "Outlook Web",
    hint: "Opens outlook.office.com compose in your browser",
  },
  {
    value: "mailto",
    label: "Default Mail App",
    hint: "Opens your OS default mail client via mailto / desktop bridge",
  },
  {
    value: "smtp",
    label: "Send In-App (SMTP)",
    hint: "Sends directly from InsureManager when SMTP is configured",
  },
];

export function getPreferredEmailMethod(): PreferredEmailMethod {
  try {
    const raw = window.localStorage.getItem(PREF_STORAGE_KEY);
    if (
      raw === "outlook_eml" ||
      raw === "outlook_web" ||
      raw === "mailto" ||
      raw === "smtp"
    ) {
      return raw;
    }
  } catch {
    // Ignore storage errors (SSR / restricted context)
  }
  return "outlook_eml";
}

export function setPreferredEmailMethod(method: PreferredEmailMethod): void {
  try {
    window.localStorage.setItem(PREF_STORAGE_KEY, method);
  } catch {
    // Ignore storage errors
  }
}

/**
 * Open the OS default email client with a pre-filled `mailto:` compose URL.
 * Uses `tauri-plugin-opener` inside the Tauri shell (Windows & Android) and
 * `window.location.href` in plain browsers.
 */
export async function openMailto(to: string, subject: string, body: string): Promise<void> {
  const url =
    `mailto:${encodeURIComponent(to)}` +
    `?subject=${encodeURIComponent(subject)}` +
    `&body=${encodeURIComponent(body)}`;

  if (isTauri()) {
    await openExternalUrl(url);
  } else {
    window.location.href = url;
  }
}

/**
 * Deliver an `.eml` Outlook draft:
 * - In the Windows desktop shell, writes to temp & opens it straight into Outlook Classic (1-click, multi-PDF).
 * - In browsers and Android, triggers a clean `.eml` file download.
 */
export async function deliverEmlBlob(
  filename: string,
  blob: Blob,
): Promise<"opened" | "downloaded"> {
  if (canOpenOutlookClassic()) {
    await openNativeFile(filename, blob);
    return "opened";
  }

  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
  return "downloaded";
}

/**
 * Copy email to clipboard with both rich HTML (for Outlook Web / New Outlook paste)
 * and plain text fallback.
 */
export async function copyFormattedEmail(
  plainText: string,
  htmlText?: string | null,
): Promise<"rich" | "plain"> {
  if (
    htmlText &&
    typeof ClipboardItem !== "undefined" &&
    typeof navigator.clipboard?.write === "function"
  ) {
    try {
      const item = new ClipboardItem({
        "text/html": new Blob([htmlText], { type: "text/html" }),
        "text/plain": new Blob([plainText], { type: "text/plain" }),
      });
      await navigator.clipboard.write([item]);
      return "rich";
    } catch {
      // Fall through to plain text copy
    }
  }

  await navigator.clipboard.writeText(plainText);
  return "plain";
}
