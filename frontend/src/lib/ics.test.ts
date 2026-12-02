import { describe, expect, it } from "vitest";
import { buildIcs } from "./ics";

describe("buildIcs", () => {
  it("emits a VEVENT with UTC stamps", () => {
    const ics = buildIcs({
      title: "Sesión de fisioterapia",
      description: "Con Laura",
      location: "Calle Mayor 14",
      startIso: "2026-05-04T08:00:00.000Z",
      endIso: "2026-05-04T08:50:00.000Z",
      uid: "appt-1@citas.local",
    });
    expect(ics).toContain("BEGIN:VEVENT");
    expect(ics).toContain("DTSTART:20260504T080000Z");
    expect(ics).toContain("DTEND:20260504T085000Z");
    expect(ics).toContain("SUMMARY:Sesión de fisioterapia");
  });
});
