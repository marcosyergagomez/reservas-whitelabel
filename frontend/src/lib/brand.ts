/** Safe brand helpers — never inject untrusted CSS into the document. */

const HEX_COLOR = /^#[0-9A-Fa-f]{6}$/;

export function isSafeBrandColor(value: string): boolean {
  return HEX_COLOR.test(value);
}

export function isSafeLogoUrl(value: string | null | undefined): value is string {
  if (!value) {
    return false;
  }
  const trimmed = value.trim();
  const lowered = trimmed.toLowerCase();
  if (
    lowered.startsWith("javascript:") ||
    lowered.startsWith("data:") ||
    lowered.startsWith("vbscript:")
  ) {
    return false;
  }
  return (
    trimmed.startsWith("/") ||
    lowered.startsWith("https://") ||
    lowered.startsWith("http://")
  );
}

/** Resolve logo/asset URLs against the Vite base path (path-hosted demos). */
export function resolvePublicAssetUrl(value: string): string {
  if (value.startsWith("http://") || value.startsWith("https://")) {
    return value;
  }
  const base = import.meta.env.BASE_URL.replace(/\/$/, "");
  if (value.startsWith("/")) {
    return `${base}${value}`;
  }
  return `${base}/${value}`;
}

export function applyBrandColor(value: string): void {
  if (!isSafeBrandColor(value)) {
    return;
  }
  document.documentElement.style.setProperty("--brand", value);
}
