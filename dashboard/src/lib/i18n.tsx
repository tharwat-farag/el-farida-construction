"use client";

import React, { createContext, useContext, useEffect, useState } from "react";

export type Locale = "en" | "ar";

const STORAGE_KEY = "siteledger-portal-lang";

export interface PortalDictionary {
  brandName: string;
  portalName: string;
  portalSubtitle: string;
  overviewHeading: string;
  overviewDescription: string;
  snapshotNotice: string;
  nav: {
    groupOverview: string;
    groupAnalytics: string;
    groupPlatform: string;
    overview: string;
    projects: string;
    finance: string;
    procurement: string;
    inventory: string;
    dataPlatform: string;
    architecture: string;
    about: string;
  };
  shell: {
    collapseSidebar: string;
    expandSidebar: string;
    openMenu: string;
    closeMenu: string;
    languageLabel: string;
    readOnlyBadge: string;
    home: string;
    phase1Label: string;
    phase2Label: string;
    footerNote: string;
  };
  placeholder: {
    badge: string;
    comingSoonNote: string;
    backToOverview: string;
    plannedScope: string;
  };
  pages: {
    projects: {
      title: string;
      subtitle: string;
      description: string;
      scope: string[];
    };
    finance: {
      title: string;
      subtitle: string;
      description: string;
      scope: string[];
    };
    procurement: {
      title: string;
      subtitle: string;
      description: string;
      scope: string[];
    };
    inventory: {
      title: string;
      subtitle: string;
      description: string;
      scope: string[];
    };
    dataPlatform: {
      title: string;
      subtitle: string;
      description: string;
      scope: string[];
    };
    architecture: {
      title: string;
      subtitle: string;
      oltpLabel: string;
      oltpTitle: string;
      oltpDesc: string;
      olapLabel: string;
      olapTitle: string;
      olapDesc: string;
      layersTitle: string;
      layersSubtitle: string;
      principlesTitle: string;
      principlesSubtitle: string;
      layers: {
        id: string;
        zone: "OLTP" | "OLAP" | "SERVING";
        name: string;
        tech: string;
        role: string;
        badge: string;
      }[];
      principles: {
        title: string;
        body: string;
      }[];
    };
    about: {
      title: string;
      subtitle: string;
      introTitle: string;
      introBody: string;
      stackTitle: string;
      stackSubtitle: string;
      statusTitle: string;
      statusSubtitle: string;
      limitationsTitle: string;
      limitationsSubtitle: string;
      modules: {
        name: string;
        tech: string;
        summary: string;
        status: string;
      }[];
      limitations: string[];
    };
  };
}

const EN_DICT: PortalDictionary = {
  brandName: "EL FARIDA CONSTRUCTION",
  portalName: "Construction Intelligence",
  portalSubtitle: "SiteLedger ERP Analytics Portal",
  overviewHeading: "Construction Intelligence",
  overviewDescription:
    "An integrated business intelligence experience for construction and real estate operations.",
  snapshotNotice: "Periodic Gold Snapshot — Read-Only Analytics",
  nav: {
    groupOverview: "Overview",
    groupAnalytics: "Analytics Modules",
    groupPlatform: "Platform & Docs",
    overview: "Executive Overview",
    projects: "Project Analytics",
    finance: "Financial Analytics",
    procurement: "Procurement Analytics",
    inventory: "Inventory Analytics",
    dataPlatform: "Data Platform",
    architecture: "System Architecture",
    about: "About the Project",
  },
  shell: {
    collapseSidebar: "Collapse sidebar",
    expandSidebar: "Expand sidebar",
    openMenu: "Open navigation menu",
    closeMenu: "Close navigation menu",
    languageLabel: "Switch language",
    readOnlyBadge: "Read-Only OLAP",
    home: "Portal",
    phase1Label: "SiteLedger Intelligence Portal",
    phase2Label: "Planned — Phase 2",
    footerNote: "EL FARIDA CONSTRUCTION · SiteLedger Intelligence Portal",
  },
  placeholder: {
    badge: "Planned for Phase 2",
    comingSoonNote:
      "This route is intentionally reserved in the Phase 1 portal shell. No placeholder metrics or synthetic charts are displayed. Interactive analytics powered by the Gold warehouse will land here in Phase 2.",
    backToOverview: "Return to Executive Overview",
    plannedScope: "Planned analytical scope",
  },
  pages: {
    projects: {
      title: "Project Analytics",
      subtitle: "Dedicated drill-down for contracting and real estate development portfolios.",
      description:
        "Project performance, physical progress, contract values, and budget variance currently appear in summary form inside Executive Overview.",
      scope: [
        "Contracting vs. Real Estate Development portfolio comparison",
        "Physical progress tracking against planned schedules",
        "Project-level budget vs. actual cost variance analysis",
        "Individual project detail drill-downs from Gold facts",
      ],
    },
    finance: {
      title: "Financial Analytics",
      subtitle: "Dedicated view for general ledger balances, revenue, and profitability.",
      description:
        "Trial balance checks and accounting summary equations are currently available inside the Finance Summary tab on Executive Overview.",
      scope: [
        "Trial Balance debit/credit verification by company",
        "Revenue, expense, and net income breakdowns",
        "Balance sheet equation reconciliation (Assets = L + E + Net Income)",
        "Multi-currency reporting disclosures without fabricated FX rates",
      ],
    },
    procurement: {
      title: "Procurement Analytics",
      subtitle: "Purchase order lifecycle, supplier spend, and fulfillment analytics.",
      description:
        "Purchase order filtering and CSV export remain available today inside the Procurement & Materials tab on Executive Overview.",
      scope: [
        "Supplier spend distribution and PO volume tracking",
        "Ordered vs. received quantity fulfillment rates",
        "Material Request to Purchase Order conversion visibility",
        "Open and partially received PO monitoring",
      ],
    },
    inventory: {
      title: "Inventory Analytics",
      subtitle: "Warehouse stock movements, material issues, and project consumption.",
      description:
        "Summary stock movement counts are currently surfaced under Procurement & Materials on Executive Overview.",
      scope: [
        "Stock movement breakdown (GRN receipts, site issues, reversals)",
        "Warehouse and material category consumption patterns",
        "Reconciliation against posted goods receipt notes",
        "Project material cost attribution visibility",
      ],
    },
    dataPlatform: {
      title: "Data Engineering Insights",
      subtitle: "Medallion pipeline observability, data quality results, and run history.",
      description:
        "Snapshot freshness and pass/fail data quality badges are currently displayed in the Executive Overview header.",
      scope: [
        "Bronze → Silver → Gold lineage and layer row counts",
        "Data Quality check breakdown (54 live automated checks)",
        "Source-to-Gold reconciliation diffs across finance and procurement",
        "Pipeline execution run metadata and lock/retry diagnostics",
      ],
    },
    architecture: {
      title: "System Architecture",
      subtitle:
        "End-to-end separation between operational ERP transactions (OLTP) and analytical reporting (OLAP).",
      oltpLabel: "Operational Workload (OLTP)",
      oltpTitle: "Transactional Core",
      oltpDesc:
        "Serves day-to-day construction workflows through FastAPI and PostgreSQL 16 with strict RBAC and multi-company isolation.",
      olapLabel: "Analytical Workload (OLAP)",
      olapTitle: "Medallion Data Platform",
      olapDesc:
        "Extracts data read-only into Bronze JSONL, normalizes into persisted Silver tables, and builds Gold star-schema facts and dimensions.",
      layersTitle: "End-to-End Data Flow",
      layersSubtitle:
        "Six decoupled layers from field mobile operations to the executive intelligence portal.",
      principlesTitle: "Core Architectural Principles",
      principlesSubtitle:
        "Design decisions enforced across the actual repository implementation.",
      layers: [
        {
          id: "01",
          zone: "OLTP",
          name: "React Native Mobile ERP",
          tech: "React Native CLI · TypeScript · EN/AR RTL",
          role: "Field & office ERP client covering projects, BOQ, material requests, purchase orders, GRN receiving, inventory, finance, and real estate.",
          badge: "Mobile Client",
        },
        {
          id: "02",
          zone: "OLTP",
          name: "FastAPI Modular Monolith",
          tech: "FastAPI · SQLAlchemy 2 · Pydantic v2 · Alembic",
          role: "Operational REST API with JWT authentication, RBAC permissions, multi-company scoping, audit logging, and Arabic/English PDF exports.",
          badge: "Backend API",
        },
        {
          id: "03",
          zone: "OLTP",
          name: "PostgreSQL 16 Database",
          tech: "PostgreSQL 16 · Alembic 0016 · Neon Ready",
          role: "System of record storing 117 public tables with tenant-aware foreign keys, partial unique indexes, and explicit migration controls.",
          badge: "Source of Truth",
        },
        {
          id: "04",
          zone: "OLAP",
          name: "Python Medallion Pipeline",
          tech: "Python · Bronze JSONL · Silver SQLite · DQ Suite",
          role: "Read-only extraction into 18 Bronze datasets, type-normalized and deduplicated into 18 persisted Silver tables with 54 automated data quality checks.",
          badge: "ETL & DQ",
        },
        {
          id: "05",
          zone: "OLAP",
          name: "Gold Dimensional Warehouse",
          tech: "Star Schema · 6 Dimensions · 4 Fact Tables",
          role: "Analytics-ready dimensional model powering project performance, budget vs. actual, procurement fulfillment, stock movements, and ledger KPIs.",
          badge: "Gold Layer",
        },
        {
          id: "06",
          zone: "SERVING",
          name: "Next.js Intelligence Portal",
          tech: "Next.js 15 App Router · TypeScript · Custom CSS",
          role: "Read-only bilingual web portal serving multi-company analytics from gold_snapshot.json and the GET /api/analytics route handler.",
          badge: "Web Portal",
        },
      ],
      principles: [
        {
          title: "OLTP / OLAP Isolation",
          body: "Analytical queries never execute against operational PostgreSQL tables. The portal reads exclusively from the generated Gold snapshot.",
        },
        {
          title: "Multi-Company Isolation",
          body: "Company scoping is preserved from operational foreign keys through Silver tables, Gold facts, and the portal company selector.",
        },
        {
          title: "Automated Data Quality",
          body: "Every pipeline run executes 54 structural, uniqueness, nullability, and source-to-Gold reconciliation checks before publishing.",
        },
        {
          title: "Periodic Snapshot Refresh",
          body: "Data freshness reflects scheduled or manual pipeline execution (periodic_snapshot), not continuous streaming or CDC.",
        },
      ],
    },
    about: {
      title: "About the Project",
      subtitle:
        "EL FARIDA CONSTRUCTION (SiteLedger) — integrated construction ERP, data engineering platform, and intelligence portal.",
      introTitle: "Project Overview",
      introBody:
        "SiteLedger is a portfolio-grade construction and real estate management platform built for small and medium contracting companies. It unifies operational field workflows, double-entry accounting, procurement, inventory, and dimensional analytics into a single cohesive repository.",
      stackTitle: "Implemented System Layers",
      stackSubtitle:
        "Actual modules implemented and verified in this repository — no unbuilt or speculative claims.",
      statusTitle: "Current Delivery Status",
      statusSubtitle: "Honest snapshot of what is complete today.",
      limitationsTitle: "Known Scope Boundaries",
      limitationsSubtitle:
        "Transparent notes for reviewers and technical interviewers.",
      modules: [
        {
          name: "Mobile ERP Application",
          tech: "React Native CLI · TypeScript",
          summary:
            "Bilingual EN/AR (RTL/LTR) mobile app covering authentication, projects, BOQ, material requests, purchase orders, GRN receiving, inventory, finance PDF exports, and real estate.",
          status: "Completed",
        },
        {
          name: "Operational Backend API",
          tech: "FastAPI · SQLAlchemy 2 · Alembic",
          summary:
            "Modular monolith backend with JWT/RBAC, multi-company isolation, procurement & inventory services, accounting ledger, and 73 passing backend tests.",
          status: "Completed",
        },
        {
          name: "Database & Cloud Prep",
          tech: "PostgreSQL 16 · Docker · Neon",
          summary:
            "Local PostgreSQL 16 with Alembic migrations up to 0016, verified backup/restore, and Neon pooled/direct deployment staging configuration.",
          status: "Verified",
        },
        {
          name: "Data Engineering Platform",
          tech: "Python · SQLite · Pytest",
          summary:
            "18 Bronze datasets, 18 persisted Silver tables, 6 Gold dimensions, 4 Gold fact tables, 54 live data quality checks, runner locking/retry, and 26 passing tests.",
          status: "Completed",
        },
        {
          name: "Intelligence Web Portal",
          tech: "Next.js 15 App Router · TypeScript",
          summary:
            "Bilingual EN/AR (RTL/LTR) portal with Executive Overview, Project/Finance/Procurement/Inventory analytics, Data Platform Observability, System Architecture, and About pages backed by sanitized Gold & pipeline snapshots.",
          status: "Completed",
        },
      ],
      limitations: [
        "Analytics refresh operates on periodic batch snapshots (periodic_snapshot), not real-time streaming or CDC.",
        "The application runs locally / in staging-ready Docker configurations; no live public production VPS is currently deployed.",
        "Inventory analytics reflect cumulative stock movements only — current on-hand stock balances and warehouse counts are not yet modeled in Gold.",
        "Individual per-check passing DQ logs are not persisted in pipeline_runs; only aggregate totals (54/54), reconciliation, and freshness are stored.",
        "The portal uses lightweight custom CSS and inline SVG charts rather than Tailwind CSS or Recharts to minimize dependencies.",
      ],
    },
  },
};

const AR_DICT: PortalDictionary = {
  brandName: "الفريدة كونستراكشن",
  portalName: "ذكاء الإنشاءات",
  portalSubtitle: "بوابة تحليلات نظام SiteLedger",
  overviewHeading: "ذكاء الإنشاءات",
  overviewDescription:
    "تجربة متكاملة لذكاء الأعمال لإدارة عمليات المقاولات والتطوير العقاري.",
  snapshotNotice: "لقطة دورية من طبقة Gold — تحليلات للقراءة فقط",
  nav: {
    groupOverview: "نظرة عامة",
    groupAnalytics: "وحدات التحليلات",
    groupPlatform: "المنصة والتوثيق",
    overview: "الملخص التنفيذي",
    projects: "تحليلات المشاريع",
    finance: "التحليلات المالية",
    procurement: "تحليلات المشتريات",
    inventory: "تحليلات المخزون",
    dataPlatform: "منصة البيانات",
    architecture: "معمارية النظام",
    about: "عن المشروع",
  },
  shell: {
    collapseSidebar: "طي القائمة الجانبية",
    expandSidebar: "توسيع القائمة الجانبية",
    openMenu: "فتح قائمة التنقل",
    closeMenu: "إغلاق قائمة التنقل",
    languageLabel: "تغيير اللغة",
    readOnlyBadge: "تحليلات للقراءة فقط",
    home: "البوابة",
    phase1Label: "بوابة ذكاء الأعمال SiteLedger",
    phase2Label: "مخطط — المرحلة الثانية",
    footerNote: "الفريدة كونستراكشن · بوابة ذكاء الأعمال SiteLedger",
  },
  placeholder: {
    badge: "مخطط للمرحلة الثانية",
    comingSoonNote:
      "تم حجز هذا المسار ضمن تأسيس المرحلة الأولى للبوابة. لا يتم عرض أي أرقام تجريبية أو رسوم بيانية غير حقيقية. ستتم إضافة التحليلات التفاعلية المرتبطة بطبقة Gold في المرحلة الثانية.",
    backToOverview: "العودة إلى الملخص التنفيذي",
    plannedScope: "النطاق التحليلي المخطط",
  },
  pages: {
    projects: {
      title: "تحليلات المشاريع",
      subtitle: "عرض تفصيلي مخصص لمحفظة مشاريع المقاولات والتطوير العقاري.",
      description:
        "تظهر حالياً مؤشرات أداء المشاريع، نسب الإنجاز، قيم العقود، وانحرافات الميزانية في شكل ملخص داخل الملخص التنفيذي.",
      scope: [
        "مقارنة محفظة المقاولات بمحفظة التطوير العقاري",
        "تتبع الإنجاز الفعلي مقابل الجداول المخططة",
        "تحليل الفارق بين الميزانية التقديرية والتكلفة الفعلية لكل مشروع",
        "تفاصيل المشاريع المستندة إلى جداول حقائق Gold",
      ],
    },
    finance: {
      title: "التحليلات المالية",
      subtitle: "واجهة مخصصة لأرصدة الأستاذ العام والإيرادات والربحية.",
      description:
        "تتوفر حالياً مطابقة ميزان المراجعة ومعادلات المركز المالي ضمن تبويب الملخص المالي في الصفحة الرئيسية.",
      scope: [
        "التحقق من توازن المدين والدائن لكل شركة",
        "تفصيل الإيرادات والمصروفات وصافي الدخل",
        "مطابقة معادلة الميزانية العمومية (الأصول = الالتزامات + حقوق الملكية + صافي الدخل)",
        "عرض العملات المتعددة دون أسعار صرف افتراضية",
      ],
    },
    procurement: {
      title: "تحليلات المشتريات",
      subtitle: "متابعة دورة أوامر الشراء وإنفاق الموردين ونسب التوريد.",
      description:
        "يتوفر حالياً تصفية أوامر الشراء وتصدير CSV ضمن تبويب المشتريات والمواد في الملخص التنفيذي.",
      scope: [
        "توزيع الإنفاق حسب الموردين وحجم أوامر الشراء",
        "نسب تنفيذ الكميات المطلوبة مقابل المستلمة",
        "متابعة تحويل طلبات المواد إلى أوامر شراء",
        "رصد أوامر الشراء المفتوحة والمستلمة جزئياً",
      ],
    },
    inventory: {
      title: "تحليلات المخزون",
      subtitle: "حركات المستودعات وصرف المواد واستهلاك المشاريع.",
      description:
        "تظهر حالياً ملخصات حركات المخزون ضمن قسم المشتريات والمواد في الملخص التنفيذي.",
      scope: [
        "تفصيل حركات المخزون (إضافات الاستلام، صرف المواقع، العكسيات)",
        "أنماط الاستهلاك حسب المستودع وفئة المواد",
        "المطابقة مع أذون الاستلام المرحلة",
        "رؤية تكلفة المواد المنسوبة للمشاريع",
      ],
    },
    dataPlatform: {
      title: "رؤى هندسة البيانات",
      subtitle: "مراقبة خط أنابيب Medallion ونتائج جودة البيانات وسجل التشغيل.",
      description:
        "تظهر حالياً شارات حداثة البيانات ونتائج جودة البيانات في رأس الملخص التنفيذي.",
      scope: [
        "تتبع تدفق البيانات Bronze → Silver → Gold وأعداد الصفوف",
        "تفصيل فحوصات جودة البيانات (54 فحصاً آلياً)",
        "نتائج المطابقة بين المصدر وطبقة Gold للمالية والمشتريات",
        "بيانات تشغيل خطوط الأنابيب وآليات القفل وإعادة المحاولة",
      ],
    },
    architecture: {
      title: "معمارية النظام",
      subtitle:
        "فصل كامل بين معاملات النظام التشغيلي (OLTP) وأحمال التحليلات التنفيذية (OLAP).",
      oltpLabel: "النظام التشغيلي (OLTP)",
      oltpTitle: "النواة التشغيلية",
      oltpDesc:
        "تدير العمليات اليومية عبر FastAPI وPostgreSQL 16 مع صلاحيات RBAC وعزل كامل بين الشركات.",
      olapLabel: "النظام التحليلي (OLAP)",
      olapTitle: "منصة بيانات Medallion",
      olapDesc:
        "تستخرج البيانات للقراءة فقط إلى ملفات Bronze JSONL، وتنقيها في جداول Silver، وتبني نموذج Gold النجمي.",
      layersTitle: "تدفق البيانات من الطرف إلى الطرف",
      layersSubtitle:
        "ست طبقات مفصولة بدءاً من التطبيق الميداني وحتى بوابة الذكاء التنفيذية.",
      principlesTitle: "المبادئ المعمارية الأساسية",
      principlesSubtitle:
        "قرارات تصميمية مطبقة فعلياً داخل هذا المستودع.",
      layers: [
        {
          id: "01",
          zone: "OLTP",
          name: "تطبيق الجوال React Native",
          tech: "React Native CLI · TypeScript · EN/AR RTL",
          role: "واجهة تشغيلية للموقع والمكتب تشمل المشاريع، المقايسات، طلبات المواد، أوامر الشراء، الاستلام، المخزون، المالية، والتطوير العقاري.",
          badge: "تطبيق الجوال",
        },
        {
          id: "02",
          zone: "OLTP",
          name: "خادم FastAPI المعياري",
          tech: "FastAPI · SQLAlchemy 2 · Pydantic v2 · Alembic",
          role: "واجهة API تشغيلية مع مصادقة JWT وصلاحيات RBAC وعزل الشركات وسجل تدقيق وتصدير تقارير PDF بالعربية والإنجليزية.",
          badge: "الخادم الخلفي",
        },
        {
          id: "03",
          zone: "OLTP",
          name: "قاعدة بيانات PostgreSQL 16",
          tech: "PostgreSQL 16 · Alembic 0016 · جاهزية Neon",
          role: "مصدر الحقيقة التشغيلي ويضم 117 جدولاً مع مفاتيح خارجية تراعي عزل الشركات وفهارس فريدة جزئية وترحيلات مضبوطة.",
          badge: "مصدر الحقيقة",
        },
        {
          id: "04",
          zone: "OLAP",
          name: "خط أنابيب Python Medallion",
          tech: "Python · Bronze JSONL · Silver SQLite · فحوصات DQ",
          role: "استخراج للقراءة فقط إلى 18 مجموعة Bronze، وتنظيف وإزالة تكرار في 18 جدول Silver مع 54 فحص جودة آلي.",
          badge: "ETL وجودة البيانات",
        },
        {
          id: "05",
          zone: "OLAP",
          name: "مستودع Gold البُعدي",
          tech: "مخطط نجمي · 6 أبعاد · 4 جداول حقائق",
          role: "نموذج تحليلي جاهز يغذي مؤشرات أداء المشاريع، الميزانية مقابل الفعلي، تنفيذ المشتريات، حركات المخزون، والمالية.",
          badge: "طبقة Gold",
        },
        {
          id: "06",
          zone: "SERVING",
          name: "بوابة Next.js الذكية",
          tech: "Next.js 15 App Router · TypeScript · CSS مخصص",
          role: "بوابة ويب ثنائية اللغة للقراءة فقط تعرض تحليلات متعددة الشركات من gold_snapshot.json ومسار GET /api/analytics.",
          badge: "بوابة الويب",
        },
      ],
      principles: [
        {
          title: "فصل OLTP عن OLAP",
          body: "لا تُنفذ أي استعلامات تحليلية على جداول PostgreSQL التشغيلية؛ البوابة تقرأ حصراً من لقطة Gold المولدة.",
        },
        {
          title: "عزل الشركات المتعددة",
          body: "يُحفظ عزل الشركات من القيود التشغيلية مروراً بجداول Silver وحقائق Gold وحتى قائمة اختيار الشركة في البوابة.",
        },
        {
          title: "فحوصات جودة البيانات الآلية",
          body: "ينفذ كل تشغيل 54 فحصاً للبنية والتفرد والقيم الفارغة والمطابقة بين المصدر وطبقة Gold قبل النشر.",
        },
        {
          title: "تحديث دوري باللقطات",
          body: "تعكس حداثة البيانات تشغيلاً دورياً أو يدوياً (periodic_snapshot)، وليست بثاً لحظياً أو CDC.",
        },
      ],
    },
    about: {
      title: "عن المشروع",
      subtitle:
        "الفريدة كونستراكشن (SiteLedger) — نظام ERP للإنشاءات ومنصة هندسة بيانات وبوابة ذكاء أعمال.",
      introTitle: "نبذة عن المشروع",
      introBody:
        "يعد SiteLedger مشروعاً متكاملاً لإدارة شركات المقاولات والتطوير العقاري الصغيرة والمتوسطة، حيث يجمع بين العمليات الميدانية والمحاسبة المزدوجة والمشتريات والمخزون والتحليلات البُعدية في مستودع واحد متماسك.",
      stackTitle: "طبقات النظام المنفذة",
      stackSubtitle: "الوحدات المنفذة والمتحقق منها فعلياً في هذا المستودع.",
      statusTitle: "حالة الإنجاز الحالية",
      statusSubtitle: "ملخص واضح ودقيق لما تم إنجازه اليوم.",
      limitationsTitle: "حدود النطاق المعروفة",
      limitationsSubtitle: "ملاحظات شفافة للمراجعين والمحكمين التقنيين.",
      modules: [
        {
          name: "تطبيق الجوال ERP",
          tech: "React Native CLI · TypeScript",
          summary:
            "تطبيق ثنائي اللغة (عربي RTL / إنجليزي LTR) يغطي المصادقة والمشاريع والمقايسات وطلبات المواد وأوامر الشراء والاستلام والمخزون وتقارير PDF المالية والعقارات.",
          status: "مكتمل",
        },
        {
          name: "الخادم الخلفي FastAPI",
          tech: "FastAPI · SQLAlchemy 2 · Alembic",
          summary:
            "معمارية معيارية مع JWT/RBAC وعزل الشركات وخدمات المشتريات والمخزون والمحاسبة مع 73 اختباراً ناجحاً.",
          status: "مكتمل",
        },
        {
          name: "قاعدة البيانات وتجهيز السحابة",
          tech: "PostgreSQL 16 · Docker · Neon",
          summary:
            "PostgreSQL 16 محلي مع ترحيلات Alembic حتى 0016 واختبارات نسخ واستعادة وتجهيز اتصال Neon.",
          status: "تم التحقق",
        },
        {
          name: "منصة هندسة البيانات",
          tech: "Python · SQLite · Pytest",
          summary:
            "18 مجموعة Bronze، 18 جدول Silver، 6 أبعاد و4 حقائق Gold، 54 فحص جودة آلي، و26 اختباراً ناجحاً.",
          status: "مكتمل",
        },
        {
          name: "بوابة الويب الذكية",
          tech: "Next.js 15 App Router · TypeScript",
          summary:
            "بوابة ثنائية اللغة (عربي RTL / إنجليزي LTR) تضم الملخص التنفيذي وتحليلات المشاريع والمالية والمشتريات والمخزون ومراقبة منصة البيانات والمعمارية والتعريف بالمشروع.",
          status: "مكتمل",
        },
      ],
      limitations: [
        "يعتمد تحديث التحليلات على لقطات دفعية دورية (periodic_snapshot) وليس البث اللحظي أو CDC.",
        "يعمل النظام محلياً وضمن تجهيزات Docker؛ لا يوجد خادم إنتاج عام منشور حالياً.",
        "تعرض تحليلات المخزون حركات المخزون التراكمية فقط؛ الرصيد المتاح حالياً وعدد المستودعات غير منمذجين بعد في طبقة Gold.",
        "لا تُحفظ سجلات الفحوصات الفردية الناجحة بشكل منفصل في pipeline_runs؛ تُحفظ الإجماليات والمطابقة والحداثة فقط.",
        "تستخدم البوابة CSS مخصص ورسوم SVG مضمنة دون Tailwind CSS أو Recharts لتقليل الاعتماديات.",
      ],
    },
  },
};

const DICTIONARIES: Record<Locale, PortalDictionary> = {
  en: EN_DICT,
  ar: AR_DICT,
};

interface I18nContextValue {
  locale: Locale;
  dir: "ltr" | "rtl";
  t: PortalDictionary;
  setLocale: (next: Locale) => void;
  toggleLocale: () => void;
}

const I18nContext = createContext<I18nContextValue>({
  locale: "en",
  dir: "ltr",
  t: EN_DICT,
  setLocale: () => undefined,
  toggleLocale: () => undefined,
});

export function I18nProvider({ children }: { children: React.ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>("en");

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY);
      if (saved === "ar" || saved === "en") {
        setLocaleState(saved);
      }
    } catch {
      // Ignore storage access errors in restricted environments.
    }
  }, []);

  useEffect(() => {
    const dir = locale === "ar" ? "rtl" : "ltr";
    document.documentElement.lang = locale;
    document.documentElement.dir = dir;
  }, [locale]);

  const setLocale = (next: Locale) => {
    setLocaleState(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // Ignore storage access errors.
    }
  };

  const toggleLocale = () => {
    setLocale(locale === "en" ? "ar" : "en");
  };

  return (
    <I18nContext.Provider
      value={{
        locale,
        dir: locale === "ar" ? "rtl" : "ltr",
        t: DICTIONARIES[locale],
        setLocale,
        toggleLocale,
      }}
    >
      {children}
    </I18nContext.Provider>
  );
}

export function useI18n(): I18nContextValue {
  return useContext(I18nContext);
}
