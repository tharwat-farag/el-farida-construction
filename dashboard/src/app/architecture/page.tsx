"use client";

import { useI18n } from "@/lib/i18n";
import {
  ContentContainer,
  PageHeader,
  SectionHeading,
  StatusBadge,
} from "@/components/portal/PortalPrimitives";

export default function ArchitecturePage() {
  const { t } = useI18n();
  const page = t.pages.architecture;

  return (
    <ContentContainer>
      <PageHeader
        eyebrow={t.nav.groupPlatform}
        title={page.title}
        subtitle={page.subtitle}
        actions={<StatusBadge tone="ok">{t.shell.readOnlyBadge}</StatusBadge>}
      />

      <div className="arch-split-grid">
        <section className="arch-zone-card oltp">
          <div className="portal-eyebrow">{page.oltpLabel}</div>
          <h2 className="card-title">{page.oltpTitle}</h2>
          <p className="portal-state-desc" style={{ marginTop: 8 }}>
            {page.oltpDesc}
          </p>
        </section>
        <section className="arch-zone-card olap">
          <div className="portal-eyebrow">{page.olapLabel}</div>
          <h2 className="card-title">{page.olapTitle}</h2>
          <p className="portal-state-desc" style={{ marginTop: 8 }}>
            {page.olapDesc}
          </p>
        </section>
      </div>

      <SectionHeading title={page.layersTitle} subtitle={page.layersSubtitle} />
      <div className="arch-layers-grid">
        {page.layers.map((layer) => (
          <article className="arch-layer-card" key={layer.id}>
            <div className="arch-layer-head">
              <span className="arch-layer-step">LAYER {layer.id}</span>
              <StatusBadge
                tone={
                  layer.zone === "OLTP"
                    ? "info"
                    : layer.zone === "OLAP"
                      ? "ok"
                      : "neutral"
                }
              >
                {layer.badge}
              </StatusBadge>
            </div>
            <h3 className="arch-layer-name">{layer.name}</h3>
            <div className="arch-layer-tech">{layer.tech}</div>
            <p className="arch-layer-role">{layer.role}</p>
          </article>
        ))}
      </div>

      <SectionHeading
        title={page.principlesTitle}
        subtitle={page.principlesSubtitle}
      />
      <div className="principles-grid">
        {page.principles.map((item) => (
          <div className="principle-card" key={item.title}>
            <h3>{item.title}</h3>
            <p>{item.body}</p>
          </div>
        ))}
      </div>
    </ContentContainer>
  );
}
