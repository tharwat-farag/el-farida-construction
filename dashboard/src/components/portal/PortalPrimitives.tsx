"use client";

import Link from "next/link";
import React from "react";

export type IconName =
  | "overview"
  | "projects"
  | "finance"
  | "procurement"
  | "inventory"
  | "data-platform"
  | "architecture"
  | "about"
  | "menu"
  | "close"
  | "collapse"
  | "globe"
  | "arrow"
  | "layers";

export function NavIcon({ name, size = 18 }: { name: IconName; size?: number }) {
  const props = {
    width: size,
    height: size,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 1.8,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    "aria-hidden": true,
  };

  switch (name) {
    case "overview":
      return (
        <svg {...props}>
          <rect x="3" y="3" width="7" height="7" rx="1.5" />
          <rect x="14" y="3" width="7" height="7" rx="1.5" />
          <rect x="3" y="14" width="7" height="7" rx="1.5" />
          <rect x="14" y="14" width="7" height="7" rx="1.5" />
        </svg>
      );
    case "projects":
      return (
        <svg {...props}>
          <path d="M3 21h18" />
          <path d="M5 21V7l7-4 7 4v14" />
          <path d="M9 11h6" />
          <path d="M9 15h6" />
        </svg>
      );
    case "finance":
      return (
        <svg {...props}>
          <path d="M3 3v18h18" />
          <path d="M7 15l4-4 3 3 5-6" />
        </svg>
      );
    case "procurement":
      return (
        <svg {...props}>
          <path d="M6 2L3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4z" />
          <path d="M3 6h18" />
          <path d="M16 10a4 4 0 0 1-8 0" />
        </svg>
      );
    case "inventory":
      return (
        <svg {...props}>
          <path d="M21 8l-9-5-9 5v8l9 5 9-5V8z" />
          <path d="M3 8l9 5 9-5" />
          <path d="M12 13v8" />
        </svg>
      );
    case "data-platform":
      return (
        <svg {...props}>
          <ellipse cx="12" cy="5" rx="8" ry="3" />
          <path d="M4 5v6c0 1.66 3.58 3 8 3s8-1.34 8-3V5" />
          <path d="M4 11v6c0 1.66 3.58 3 8 3s8-1.34 8-3v-6" />
        </svg>
      );
    case "architecture":
      return (
        <svg {...props}>
          <rect x="3" y="3" width="6" height="6" rx="1" />
          <rect x="15" y="3" width="6" height="6" rx="1" />
          <rect x="9" y="15" width="6" height="6" rx="1" />
          <path d="M6 9v3a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2V9" />
          <path d="M12 14v1" />
        </svg>
      );
    case "about":
      return (
        <svg {...props}>
          <circle cx="12" cy="12" r="9" />
          <path d="M12 16v-4" />
          <path d="M12 8h.01" />
        </svg>
      );
    case "menu":
      return (
        <svg {...props}>
          <path d="M4 6h16" />
          <path d="M4 12h16" />
          <path d="M4 18h16" />
        </svg>
      );
    case "close":
      return (
        <svg {...props}>
          <path d="M18 6L6 18" />
          <path d="M6 6l12 12" />
        </svg>
      );
    case "collapse":
      return (
        <svg {...props}>
          <path d="M11 17l-5-5 5-5" />
          <path d="M18 17l-5-5 5-5" />
        </svg>
      );
    case "globe":
      return (
        <svg {...props}>
          <circle cx="12" cy="12" r="9" />
          <path d="M3 12h18" />
          <path d="M12 3a14 14 0 0 1 0 18" />
          <path d="M12 3a14 14 0 0 0 0 18" />
        </svg>
      );
    case "arrow":
      return (
        <svg {...props}>
          <path d="M5 12h14" />
          <path d="M13 6l6 6-6 6" />
        </svg>
      );
    case "layers":
      return (
        <svg {...props}>
          <path d="M12 2L2 7l10 5 10-5-10-5z" />
          <path d="M2 17l10 5 10-5" />
          <path d="M2 12l10 5 10-5" />
        </svg>
      );
  }
}

export type BadgeTone = "ok" | "info" | "warn" | "danger" | "neutral";

export function StatusBadge({
  tone = "neutral",
  children,
}: {
  tone?: BadgeTone;
  children: React.ReactNode;
}) {
  const toneClass =
    tone === "ok"
      ? "badge-ok"
      : tone === "info"
        ? "badge-info"
        : tone === "warn"
          ? "badge-warn"
          : tone === "danger"
            ? "badge-danger"
            : "";
  return <span className={`badge ${toneClass}`.trim()}>{children}</span>;
}

export function ContentContainer({ children }: { children: React.ReactNode }) {
  return <div className="portal-content">{children}</div>;
}

export function Breadcrumbs({
  items,
}: {
  items: { label: string; href?: string }[];
}) {
  return (
    <nav className="portal-breadcrumbs" aria-label="Breadcrumb">
      {items.map((item, idx) => (
        <React.Fragment key={`${item.label}-${idx}`}>
          {idx > 0 && <span className="portal-crumb-sep">/</span>}
          {item.href ? (
            <Link href={item.href} className="portal-crumb-link">
              {item.label}
            </Link>
          ) : (
            <span className="portal-crumb-current">{item.label}</span>
          )}
        </React.Fragment>
      ))}
    </nav>
  );
}

export function PageHeader({
  eyebrow,
  title,
  subtitle,
  actions,
}: {
  eyebrow?: string;
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="portal-page-header">
      <div className="portal-page-header-text">
        {eyebrow && <div className="portal-eyebrow">{eyebrow}</div>}
        <h1 className="portal-page-title">{title}</h1>
        {subtitle && <p className="portal-page-subtitle">{subtitle}</p>}
      </div>
      {actions && <div className="portal-page-actions">{actions}</div>}
    </div>
  );
}

export function SectionHeading({
  title,
  subtitle,
  action,
}: {
  title: string;
  subtitle?: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="portal-section-heading">
      <div>
        <h2 className="portal-section-title">{title}</h2>
        {subtitle && <p className="portal-section-subtitle">{subtitle}</p>}
      </div>
      {action && <div>{action}</div>}
    </div>
  );
}

export function EmptyState({
  title,
  description,
  icon = "layers",
  action,
}: {
  title: string;
  description: string;
  icon?: IconName;
  action?: React.ReactNode;
}) {
  return (
    <div className="portal-state-card">
      <div className="portal-state-icon">
        <NavIcon name={icon} size={22} />
      </div>
      <h3 className="portal-state-title">{title}</h3>
      <p className="portal-state-desc">{description}</p>
      {action && <div className="portal-state-action">{action}</div>}
    </div>
  );
}

export function PlaceholderState({
  icon,
  badge,
  title,
  description,
  notice,
  scopeTitle,
  scopeItems,
  ctaLabel,
  ctaHref = "/",
}: {
  icon: IconName;
  badge: string;
  title: string;
  description: string;
  notice: string;
  scopeTitle: string;
  scopeItems: string[];
  ctaLabel: string;
  ctaHref?: string;
}) {
  return (
    <div className="portal-placeholder-wrap">
      <div className="portal-placeholder-card">
        <div className="portal-placeholder-top">
          <div className="portal-state-icon">
            <NavIcon name={icon} size={22} />
          </div>
          <StatusBadge tone="info">{badge}</StatusBadge>
        </div>
        <h2 className="portal-placeholder-title">{title}</h2>
        <p className="portal-placeholder-desc">{description}</p>
        <div className="portal-placeholder-notice">{notice}</div>

        <div className="portal-scope-box">
          <div className="portal-scope-title">{scopeTitle}</div>
          <ul className="portal-scope-list">
            {scopeItems.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>

        <div className="portal-placeholder-actions">
          <Link href={ctaHref} className="portal-btn-primary">
            {ctaLabel}
          </Link>
        </div>
      </div>
    </div>
  );
}

export function LoadingState({ label = "Loading..." }: { label?: string }) {
  return (
    <div className="portal-state-card" role="status" aria-live="polite">
      <div className="portal-spinner" aria-hidden="true" />
      <p className="portal-state-desc">{label}</p>
    </div>
  );
}
