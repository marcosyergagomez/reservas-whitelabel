/** Project UTC / aware ISO strings into the business timezone for display. */

export function formatInTimezone(
  iso: string,
  timeZone: string,
  options: Intl.DateTimeFormatOptions,
): string {
  return new Intl.DateTimeFormat("es-ES", { timeZone, ...options }).format(
    new Date(iso),
  );
}

export function formatDateLong(iso: string, timeZone: string): string {
  return formatInTimezone(iso, timeZone, {
    weekday: "long",
    day: "numeric",
    month: "long",
  });
}

export function formatTime(iso: string, timeZone: string): string {
  return formatInTimezone(iso, timeZone, {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

export function formatDateTime(iso: string, timeZone: string): string {
  return formatInTimezone(iso, timeZone, {
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

export function toDateKey(iso: string, timeZone: string): string {
  return formatInTimezone(iso, timeZone, {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  })
    .split("/")
    .reverse()
    .join("-");
}

/** Local calendar YYYY-MM-DD for a business timezone "today". */
export function todayInTimezone(timeZone: string): string {
  return toDateKey(new Date().toISOString(), timeZone);
}

export function addDays(dateKey: string, days: number): string {
  const [y, m, d] = dateKey.split("-").map(Number);
  const utc = new Date(Date.UTC(y, m - 1, d));
  utc.setUTCDate(utc.getUTCDate() + days);
  const year = utc.getUTCFullYear();
  const month = String(utc.getUTCMonth() + 1).padStart(2, "0");
  const day = String(utc.getUTCDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function dayBoundsIso(dateKey: string, timeZone: string): {
  from: string;
  to: string;
} {
  // Construct noon UTC and format parts in TZ to build local midnight via offset.
  // Simpler approach: use temporal-like offset from Intl.
  const probe = new Date(`${dateKey}T12:00:00Z`);
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone,
    timeZoneName: "shortOffset",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  }).formatToParts(probe);

  const get = (type: string): string =>
    parts.find((p) => p.type === type)?.value ?? "00";

  const offsetRaw = get("timeZoneName"); // e.g. GMT+2 / GMT+02:00 / UTC
  const offset = normalizeOffset(offsetRaw);
  const next = addDays(dateKey, 1);
  return {
    from: `${dateKey}T00:00:00${offset}`,
    to: `${next}T00:00:00${offset}`,
  };
}

function normalizeOffset(raw: string): string {
  if (raw === "UTC" || raw === "GMT") {
    return "+00:00";
  }
  const match = raw.match(/GMT([+-])(\d{1,2})(?::?(\d{2}))?/);
  if (!match) {
    return "+00:00";
  }
  const sign = match[1];
  const hours = match[2].padStart(2, "0");
  const minutes = (match[3] ?? "00").padStart(2, "0");
  return `${sign}${hours}:${minutes}`;
}

export function priceLabel(cents: number): string {
  return new Intl.NumberFormat("es-ES", {
    style: "currency",
    currency: "EUR",
  }).format(cents / 100);
}
