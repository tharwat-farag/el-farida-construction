# EL FARIDA CONSTRUCTION (SiteLedger) — System Architecture Diagram

Editable Mermaid source for the system architecture rendered in [`docs/assets/architecture.png`](assets/architecture.png).

Operational ERP workloads and analytical data-engineering workloads are **strictly separated**. The data platform reads from PostgreSQL using a **read-only transaction** (`SET TRANSACTION READ ONLY`) and **never** writes back to the operational database.

```mermaid
flowchart TB
  subgraph Client["Operational Client Layer"]
    Mobile["React Native Mobile ERP\n(Android / iOS • TypeScript)\nBilingual EN/AR • RTL/LTR"]
  end

  subgraph Edge["Edge & Security"]
    Nginx["Nginx Reverse Proxy\nHTTPS / TLS 1.2–1.3\nSecurity Headers & ACME"]
  end

  subgraph Backend["Backend API Layer (Non-Root Container)"]
    API["FastAPI Application\nSQLAlchemy 2 • Pydantic v2\nArabic/English PDF Engine"]
    Auth["Security Controls\nArgon2id • JWT Rotation\nRBAC & Tenant Isolation"]
    API --- Auth
  end

  subgraph OperationalDB["Operational Database"]
    PG[("PostgreSQL 16 (Local / Neon)\n117 Tables • Alembic 0001–0016\nImmutable Audit & Triggers")]
  end

  subgraph DataPlatform["Analytical Data Platform (Isolated Workload)"]
    direction LR
    Extract["Read-Only Extractor\nSET TRANSACTION READ ONLY"]
    Bronze["Bronze Layer\nRaw JSONL Snapshots\n(18 ERP Tables)"]
    Silver["Silver Layer\n18 Persisted silver_* Tables\n(Typed, Deduped)"]
    Gold["Gold Layer\n6 dim_* & 4 fact_* Tables\n+ 54 DQ Checks & pipeline_runs"]
    Extract --> Bronze --> Silver --> Gold
  end

  subgraph Analytics["Executive Analytics Layer"]
    Dash["Next.js 15 Analytics Dashboard\nMulti-Company Gold Snapshot\n+ GET /api/analytics"]
  end

  Mobile -->|"HTTPS REST API"| Nginx
  Nginx -->|"Internal Network"| API
  API -->|"Pooled TLS (-pooler)\nRead / Write ERP"| PG
  PG -.->|"Read-Only Extraction\n(No Write-Back)"| Extract
  Gold -->|"gold_snapshot.json\n(periodic_snapshot)"| Dash
```

## Workload Separation Guarantees

| Boundary | Operational ERP | Analytical Data Platform |
| --- | --- | --- |
| **Database** | PostgreSQL 16 (`elfarida_db` / Neon PG 16) | Isolated SQLite Warehouse (`siteledger_analytics.db`, `29` tables) |
| **Access Mode** | Read / Write via FastAPI Services & RBAC | `SET TRANSACTION READ ONLY` extraction only |
| **Schema** | Normalized OLTP (`117` tables, `511` FKs) | Medallion Bronze (`18`) → Silver (`18`) → Gold (`6` dim + `4` fact) + `pipeline_runs` |
| **Consumer** | React Native Mobile App (via Nginx + FastAPI) | Next.js 15 Dashboard (multi-company snapshot + `GET /api/analytics`) |
| **Migrations** | Alembic `0001`–`0016` via direct unpooled endpoint | Safeguarded runner (`runner.py`) with atomic lock, retry & `54` DQ checks |
