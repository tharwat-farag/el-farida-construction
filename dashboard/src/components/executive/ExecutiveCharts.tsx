"use client";

import React from "react";

export interface DonutSlice {
  key: string;
  label: string;
  value: number;
  color: string;
  detail?: string;
}

export function DonutChart({
  title,
  subtitle,
  centerValue,
  centerLabel,
  slices,
  emptyLabel,
}: {
  title: string;
  subtitle?: string;
  centerValue: string | number;
  centerLabel: string;
  slices: DonutSlice[];
  emptyLabel: string;
}) {
  const total = slices.reduce((sum, s) => sum + s.value, 0);
  const radius = 56;
  const circumference = 2 * Math.PI * radius;

  let offset = 0;
  const segments = slices
    .filter((s) => s.value > 0)
    .map((s) => {
      const length = total > 0 ? (s.value / total) * circumference : 0;
      const seg = { ...s, length, dashOffset: -offset };
      offset += length;
      return seg;
    });

  return (
    <article className="exec-chart-card">
      <div className="exec-chart-head">
        <div>
          <h3 className="exec-chart-title">{title}</h3>
          {subtitle && <p className="exec-chart-subtitle">{subtitle}</p>}
        </div>
      </div>

      {total <= 0 ? (
        <div className="exec-chart-empty">{emptyLabel}</div>
      ) : (
        <div className="exec-donut-wrap">
          <div className="exec-donut-svg-wrap">
            <svg
              viewBox="0 0 148 148"
              width="148"
              height="148"
              role="img"
              aria-label={title}
            >
              <circle
                cx="74"
                cy="74"
                r={radius}
                fill="none"
                stroke="#172b4d"
                strokeWidth="18"
              />
              {segments.map((seg) => (
                <circle
                  key={seg.key}
                  cx="74"
                  cy="74"
                  r={radius}
                  fill="none"
                  stroke={seg.color}
                  strokeWidth="18"
                  strokeDasharray={`${seg.length} ${circumference}`}
                  strokeDashoffset={seg.dashOffset}
                  transform="rotate(-90 74 74)"
                >
                  <title>
                    {seg.label}: {seg.value}
                    {seg.detail ? ` (${seg.detail})` : ""}
                  </title>
                </circle>
              ))}
              <text
                x="74"
                y="70"
                textAnchor="middle"
                fill="#f1f5f9"
                fontSize="24"
                fontWeight="700"
              >
                {centerValue}
              </text>
              <text
                x="74"
                y="88"
                textAnchor="middle"
                fill="#94a3b8"
                fontSize="11"
                fontWeight="600"
              >
                {centerLabel}
              </text>
            </svg>
          </div>

          <ul className="exec-legend">
            {slices.map((s) => (
              <li key={s.key} className="exec-legend-row">
                <span className="exec-legend-label">
                  <svg width="10" height="10" aria-hidden="true">
                    <rect width="10" height="10" rx="3" fill={s.color} />
                  </svg>
                  <span>{s.label}</span>
                </span>
                <span className="exec-legend-val">
                  <strong>{s.value}</strong>
                  {s.detail ? (
                    <span className="exec-legend-detail">{s.detail}</span>
                  ) : null}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </article>
  );
}

export interface HorizontalBarItem {
  key: string;
  label: string;
  value: number;
  displayValue: string;
  color: string;
  secondary?: string;
}

export function HorizontalBarChart({
  title,
  subtitle,
  items,
  emptyLabel,
  footnote,
}: {
  title: string;
  subtitle?: string;
  items: HorizontalBarItem[];
  emptyLabel: string;
  footnote?: string;
}) {
  const maxVal = items.reduce((m, i) => Math.max(m, Math.abs(i.value)), 0);

  return (
    <article className="exec-chart-card">
      <div className="exec-chart-head">
        <div>
          <h3 className="exec-chart-title">{title}</h3>
          {subtitle && <p className="exec-chart-subtitle">{subtitle}</p>}
        </div>
      </div>

      {items.length === 0 || maxVal === 0 ? (
        <div className="exec-chart-empty">{emptyLabel}</div>
      ) : (
        <div className="exec-bars-list">
          {items.map((item) => {
            const pct = Math.max(
              2,
              Math.min(100, (Math.abs(item.value) / maxVal) * 100)
            );
            return (
              <div className="exec-bar-item" key={item.key}>
                <div className="exec-bar-meta">
                  <span className="exec-bar-label">{item.label}</span>
                  <span className="exec-bar-value">
                    {item.displayValue}
                    {item.secondary ? (
                      <span className="exec-bar-secondary">
                        {" "}
                        {item.secondary}
                      </span>
                    ) : null}
                  </span>
                </div>
                <svg
                  className="exec-bar-svg"
                  viewBox="0 0 100 8"
                  preserveAspectRatio="none"
                  role="img"
                  aria-label={`${item.label}: ${item.displayValue}`}
                >
                  <title>
                    {item.label}: {item.displayValue}
                  </title>
                  <rect x="0" y="0" width="100" height="8" rx="4" fill="#172b4d" />
                  <rect
                    x="0"
                    y="0"
                    width={pct}
                    height="8"
                    rx="4"
                    fill={item.color}
                  />
                </svg>
              </div>
            );
          })}
        </div>
      )}

      {footnote && <p className="exec-chart-footnote">{footnote}</p>}
    </article>
  );
}
