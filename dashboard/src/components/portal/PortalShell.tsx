"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import React, { useEffect, useState } from "react";
import { useI18n } from "@/lib/i18n";
import {
  Breadcrumbs,
  NavIcon,
  StatusBadge,
  type IconName,
} from "./PortalPrimitives";

const SIDEBAR_STORAGE_KEY = "siteledger-portal-sidebar-collapsed";

interface NavItemDef {
  href: string;
  labelKey:
    | "overview"
    | "projects"
    | "finance"
    | "procurement"
    | "inventory"
    | "dataPlatform"
    | "architecture"
    | "about";
  icon: IconName;
  group: "overview" | "analytics" | "platform";
  phase2?: boolean;
}

const NAV_ITEMS: NavItemDef[] = [
  { href: "/", labelKey: "overview", icon: "overview", group: "overview" },
  {
    href: "/projects",
    labelKey: "projects",
    icon: "projects",
    group: "analytics",
  },
  {
    href: "/finance",
    labelKey: "finance",
    icon: "finance",
    group: "analytics",
  },
  {
    href: "/procurement",
    labelKey: "procurement",
    icon: "procurement",
    group: "analytics",
  },
  {
    href: "/inventory",
    labelKey: "inventory",
    icon: "inventory",
    group: "analytics",
  },
  {
    href: "/data-platform",
    labelKey: "dataPlatform",
    icon: "data-platform",
    group: "analytics",
  },
  {
    href: "/architecture",
    labelKey: "architecture",
    icon: "architecture",
    group: "platform",
  },
  { href: "/about", labelKey: "about", icon: "about", group: "platform" },
];

export default function PortalShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { locale, dir, t, toggleLocale } = useI18n();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(SIDEBAR_STORAGE_KEY);
      if (saved === "1") {
        setCollapsed(true);
      }
    } catch {
      // Ignore storage access errors.
    }
  }, []);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  const toggleCollapsed = () => {
    setCollapsed((prev) => {
      const next = !prev;
      try {
        window.localStorage.setItem(SIDEBAR_STORAGE_KEY, next ? "1" : "0");
      } catch {
        // Ignore storage errors.
      }
      return next;
    });
  };

  const activeItem =
    NAV_ITEMS.find((item) =>
      item.href === "/" ? pathname === "/" : pathname?.startsWith(item.href)
    ) ?? NAV_ITEMS[0];

  const breadcrumbItems =
    activeItem.href === "/"
      ? [{ label: t.shell.home }, { label: t.nav.overview }]
      : [
          { label: t.shell.home, href: "/" },
          { label: t.nav[activeItem.labelKey] },
        ];

  const groups: {
    key: "overview" | "analytics" | "platform";
    label: string;
  }[] = [
    { key: "overview", label: t.nav.groupOverview },
    { key: "analytics", label: t.nav.groupAnalytics },
    { key: "platform", label: t.nav.groupPlatform },
  ];

  return (
    <div
      className={`portal-root ${collapsed ? "sidebar-collapsed" : ""} ${
        mobileOpen ? "mobile-nav-open" : ""
      }`}
      dir={dir}
    >
      {/* Mobile Backdrop */}
      {mobileOpen && (
        <button
          type="button"
          className="portal-backdrop"
          aria-label={t.shell.closeMenu}
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside className="portal-sidebar" aria-label="Portal Navigation">
        <div className="portal-sidebar-brand">
          <Link href="/" className="portal-brand-link">
            <div className="portal-brand-mark" aria-hidden="true">
              EF
            </div>
            <div className="portal-brand-copy">
              <span className="portal-brand-title">{t.portalName}</span>
              <span className="portal-brand-sub">{t.brandName}</span>
            </div>
          </Link>
          <button
            type="button"
            className="portal-icon-btn portal-mobile-close"
            onClick={() => setMobileOpen(false)}
            aria-label={t.shell.closeMenu}
          >
            <NavIcon name="close" size={18} />
          </button>
        </div>

        <nav className="portal-nav">
          {groups.map((group) => {
            const items = NAV_ITEMS.filter((i) => i.group === group.key);
            return (
              <div className="portal-nav-group" key={group.key}>
                <div className="portal-nav-group-label">{group.label}</div>
                {items.map((item) => {
                  const isActive =
                    item.href === "/"
                      ? pathname === "/"
                      : pathname?.startsWith(item.href);
                  const label = t.nav[item.labelKey];
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className={`portal-nav-item ${isActive ? "active" : ""}`}
                      title={collapsed ? label : undefined}
                      aria-current={isActive ? "page" : undefined}
                    >
                      <span className="portal-nav-icon">
                        <NavIcon name={item.icon} size={18} />
                      </span>
                      <span className="portal-nav-label">{label}</span>
                      {item.phase2 && (
                        <span className="portal-nav-pill" aria-hidden="true">
                          P2
                        </span>
                      )}
                    </Link>
                  );
                })}
              </div>
            );
          })}
        </nav>

        <div className="portal-sidebar-footer">
          <button
            type="button"
            className="portal-collapse-btn"
            onClick={toggleCollapsed}
            aria-label={
              collapsed ? t.shell.expandSidebar : t.shell.collapseSidebar
            }
            title={collapsed ? t.shell.expandSidebar : t.shell.collapseSidebar}
          >
            <span
              className={`portal-collapse-icon ${collapsed ? "is-collapsed" : ""}`}
            >
              <NavIcon name="collapse" size={16} />
            </span>
            <span className="portal-nav-label">
              {collapsed ? t.shell.expandSidebar : t.shell.collapseSidebar}
            </span>
          </button>
        </div>
      </aside>

      {/* Main Column */}
      <div className="portal-main">
        <header className="portal-topbar">
          <div className="portal-topbar-start">
            <button
              type="button"
              className="portal-icon-btn portal-mobile-trigger"
              onClick={() => setMobileOpen(true)}
              aria-label={t.shell.openMenu}
            >
              <NavIcon name="menu" size={18} />
            </button>
            <Breadcrumbs items={breadcrumbItems} />
          </div>
          <div className="portal-topbar-end">
            <span className="portal-desktop-badge">
              <StatusBadge tone="ok">{t.shell.readOnlyBadge}</StatusBadge>
            </span>
            <button
              type="button"
              className="portal-lang-btn"
              onClick={toggleLocale}
              aria-label={t.shell.languageLabel}
              title={t.shell.languageLabel}
            >
              <NavIcon name="globe" size={15} />
              <span>{locale === "en" ? "العربية" : "English"}</span>
            </button>
          </div>
        </header>

        <main className="portal-body">{children}</main>

        <footer className="portal-global-footer">
          <span>{t.shell.footerNote}</span>
          <span>{t.shell.phase1Label}</span>
        </footer>
      </div>
    </div>
  );
}
