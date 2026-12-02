import type { ReactNode } from "react";
import type { BusinessConfig } from "../api/types";
import { isSafeLogoUrl, resolvePublicAssetUrl } from "../lib/brand";

interface Props {
  config: BusinessConfig;
  eyebrow?: string;
  showContact?: boolean;
  trailing?: ReactNode;
}

export default function BrandHeader({
  config,
  eyebrow = "Reserva online",
  showContact = true,
  trailing,
}: Props) {
  return (
    <header className="space-y-2">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 space-y-2">
          {isSafeLogoUrl(config.logo_url) ? (
            <img
              src={resolvePublicAssetUrl(config.logo_url)}
              alt=""
              className="h-12 w-12 rounded-xl object-cover"
              width={48}
              height={48}
            />
          ) : null}
          <p
            className="text-xs font-semibold uppercase tracking-[0.16em]"
            style={{ color: "var(--brand)" }}
          >
            {eyebrow}
          </p>
          <h1 className="font-display text-3xl leading-tight text-ink">{config.business_name}</h1>
          {showContact && config.address ? (
            <p className="text-sm text-ink/60">{config.address}</p>
          ) : null}
          {showContact && config.contact_phone ? (
            <p className="text-sm text-ink/60">{config.contact_phone}</p>
          ) : null}
        </div>
        {trailing ? <div className="shrink-0 pt-1">{trailing}</div> : null}
      </div>
    </header>
  );
}

export function SegmentBar({
  total,
  activeIndex,
}: {
  total: number;
  activeIndex: number;
}) {
  return (
    <div className="flex gap-2" aria-hidden="true">
      {Array.from({ length: total }, (_, i) => (
        <span
          key={i}
          className={`h-1.5 flex-1 rounded-full ${
            i <= activeIndex ? "bg-[var(--brand)]" : "bg-line"
          }`}
        />
      ))}
    </div>
  );
}
