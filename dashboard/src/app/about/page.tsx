"use client";

import { useI18n } from "@/lib/i18n";
import {
  ContentContainer,
  PageHeader,
  SectionHeading,
  StatusBadge,
} from "@/components/portal/PortalPrimitives";

export default function AboutPage() {
  const { t } = useI18n();
  const page = t.pages.about;

  return (
    <ContentContainer>
      <PageHeader
        eyebrow={t.nav.groupPlatform}
        title={page.title}
        subtitle={page.subtitle}
        actions={<StatusBadge tone="ok">{t.shell.phase1Label}</StatusBadge>}
      />

      <section className="card">
        <h2 className="card-title" style={{ marginBottom: 8 }}>
          {page.introTitle}
        </h2>
        <p className="portal-placeholder-desc">{page.introBody}</p>
      </section>

      <SectionHeading title={page.stackTitle} subtitle={page.stackSubtitle} />
      <div className="about-modules-grid">
        {page.modules.map((mod) => (
          <article className="arch-layer-card" key={mod.name}>
            <div className="arch-layer-head">
              <h3 className="arch-layer-name">{mod.name}</h3>
              <StatusBadge
                tone={
                  mod.status === "Phase 1" || mod.status === "المرحلة 1"
                    ? "info"
                    : "ok"
                }
              >
                {mod.status}
              </StatusBadge>
            </div>
            <div className="arch-layer-tech">{mod.tech}</div>
            <p className="arch-layer-role">{mod.summary}</p>
          </article>
        ))}
      </div>

      <section className="card">
        <SectionHeading
          title={page.limitationsTitle}
          subtitle={page.limitationsSubtitle}
        />
        <ul className="portal-scope-list">
          {page.limitations.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      </section>
    </ContentContainer>
  );
}
