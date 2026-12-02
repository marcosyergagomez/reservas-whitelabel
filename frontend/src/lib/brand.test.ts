import { describe, expect, it } from "vitest";
import { isSafeBrandColor, isSafeLogoUrl } from "./brand";

describe("isSafeBrandColor", () => {
  it("accepts hex RGB", () => {
    expect(isSafeBrandColor("#0F766E")).toBe(true);
    expect(isSafeBrandColor("#abcdef")).toBe(true);
  });

  it("rejects CSS injection payloads", () => {
    expect(isSafeBrandColor("red")).toBe(false);
    expect(isSafeBrandColor("#fff")).toBe(false);
    expect(isSafeBrandColor("#0F766E; } body { display:none")).toBe(false);
  });
});

describe("isSafeLogoUrl", () => {
  it("allows relative and http(s) urls", () => {
    expect(isSafeLogoUrl("/assets/logo.svg")).toBe(true);
    expect(isSafeLogoUrl("https://cdn.example.com/a.png")).toBe(true);
  });

  it("rejects unsafe or opaque values", () => {
    expect(isSafeLogoUrl("javascript:alert(1)")).toBe(false);
    expect(isSafeLogoUrl("data:image/png;base64,xx")).toBe(false);
    expect(isSafeLogoUrl("ftp://x")).toBe(false);
    expect(isSafeLogoUrl(null)).toBe(false);
  });
});
