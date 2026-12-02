/** Safe brand helpers — never inject untrusted CSS into the document. */

const HEX_COLOR = /^#[0-9A-Fa-f]{6}$/;

export function isSafeBrandColor(value: string): boolean {
  return HEX_COLOR.test(value);
}

export function applyBrandColor(value: string): void {
  if (!isSafeBrandColor(value)) {
    return;
  }
  document.documentElement.style.setProperty("--brand", value);
}
