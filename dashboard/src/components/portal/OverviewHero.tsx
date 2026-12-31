"use client";

import { useI18n } from "@/lib/i18n";
import { StatusBadge } from "@/components/portal/PortalPrimitives";

export default function OverviewHero() {
  const { t } = useI18n();

  return (
    <section className="portal-hero-banner" aria-label={t.overviewHeading}>
      <div>
        <div className="portal-eyebrow">{t.brandName}</div>
        <h1 className="portal-page-title">{t.overviewHeading}</h1>
        <p className="portal-page-subtitle">{t.overviewDescription}</p>
      </div>
      <div className="portal-page-actions">
        <StatusBadge tone="ok">{t.snapshotNotice}</StatusBadge>
      </div>
    </section>
  );
}
