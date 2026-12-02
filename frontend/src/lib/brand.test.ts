import { describe, expect, it } from "vitest";
import { isSafeBrandColor } from "./brand";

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
