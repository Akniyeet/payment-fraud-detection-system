# Standards Applicability Check and Architecture Decision Records (ADR)

**Component:** PA2 – Standards Compliance & Architectural Decisions  
**Authors:** Maksatova Akniyet (SE-2409), Kadyrbek Askartau (SE-2409), with technology benchmarks by Mozgovoi Roman (SE-2419)  
**Repository:** `https://github.com/Akniyeet/payment-fraud-detection-system`  
**Status:** Baseline for PA2 (`pa2`)  

---

## 1. Standards Applicability Check

In accordance with PA2 engineering requirements, relevant international software engineering standards, payment industry controls, and domestic (Republic of Kazakhstan) legal requirements were evaluated for applicability rather than copied verbatim.

### 1.1. International Standards: ISO/IEC/IEEE 29148 & ISO/IEC/IEEE 42010

| Standard | Specific Clause / Guidance | Applicability | How Applied in This Project | Repository Evidence |
| :--- | :--- | :---: | :--- | :--- |
| **ISO/IEC/IEEE 29148:2018** *(Requirements Engineering)* | Requirement characteristics (unambiguous, singular, verifiable, traceable) | **Applicable** | Every mandatory requirement (`FR-1..FR-8`, `NFR-1..NFR-5`) has a unique ID, MoSCoW priority, numeric threshold, and Given-When-Then acceptance test (`AT-01..AT-11`). | `docs/06_requirements_specification.md` |
| **ISO/IEC/IEEE 29148:2018** | Stakeholder-to-system traceability | **Applicable** | System requirements trace upstream to empirical survey data ($N=30$) and 4 stakeholder interviews, and downstream to YouTrack tasks (`PFD-1..PFD-32`) and test cases. | `docs/02_evidence_of_relevance.md`, `docs/09_verification_and_evaluation_plan.md` |
| **ISO/IEC/IEEE 29148:2018** | Formal acquisition/contractual RFPs | **Not Applicable** | Academic capstone project without commercial procurement bidding; skipped to avoid unnecessary boilerplate. | — |
| **ISO/IEC/IEEE 42010:2022** *(Architecture Description)* | Stakeholder concerns mapped to architecture viewpoints & views | **Applicable** | Five complementary views address distinct stakeholder concerns: System Context (scope), Use Case (actor workflows), Component (static decomposition), Sequence (sync latency & circuit-breaker flow), and State (transaction/triage lifecycle). | `docs/07_architecture.md`, `architecture/*.puml` |
| **ISO/IEC/IEEE 42010:2022** | Architecture Rationale & Decision Records | **Applicable** | Major structural and technology decisions are documented with weighted trade-off matrices and formal ADRs (`ADR-001` to `ADR-004`). | `docs/05_technology_comparison.md`, Section 2 below |
| **ISO/IEC/IEEE 42010:2022** | Multi-organization enterprise governance views | **Not Applicable** | Single self-hosted Docker Compose capstone deployment; enterprise governance views are out of scope. | — |

### 1.2. Industry & National (Republic of Kazakhstan) Requirements

*Note: National legal applicability has been preliminarily identified by the team and queued for formal confirmation with Academic Supervisor Khaimuldin Nursultan during the next supervisory review.*

| Regulation / Standard | Jurisdiction | Applicability | Concrete Design & Implementation Impact |
| :--- | :--- | :---: | :--- |
| **Law of the Republic of Kazakhstan No. 94-V "On Personal Data and Their Protection"** (21 May 2013, as amended) | Domestic (RK) | **Applicable (Data Minimization & Protection)** | Raw personal identifiers (cardholder names, addresses, birth dates, unmasked card numbers) are never ingested or stored by the scoring pipeline. `data_pipeline` discards PII columns and replaces card identifiers with keyed HMAC-SHA-256 tokens (`CARD_TOKEN_SALT` kept strictly out of Git). |
| **Law of the Republic of Kazakhstan No. 11-VI "On Payments and Payment Systems"** (26 July 2016) & NBK Information Security Guidelines | Domestic (RK) | **Applicable (Auditability & Fraud Controls)** | Enforces immutable audit logging of every payment risk verdict and analyst override (`FR-6`), plus deterministic decision thresholds and explainable risk factors (`NFR-5`) for dispute/regulatory traceability. Live banking settlement rails are explicitly out of scope (`FR-8`). |
| **PCI DSS v4.0** (Requirements 3 & 4 — Account Data Protection) | International Payment Industry | **Applicable (Design Constraint)** | No plaintext Primary Account Numbers (PAN) or CVV are accepted, logged, or stored (`NFR-4`). Automated regex security audit verifies zero plaintext PAN/CVV leakage across logs, Redis, and PostgreSQL. Transport encryption via TLS 1.3 is specified for production deployment. |

---

## 2. Architecture Decision Records (ADRs)

Quantitative scoring tables supporting these decisions originate from `docs/05_technology_comparison.md` (weighted criteria: Latency 25%, Fault Isolation 20%, Consistency & Parity 20%, Resource Footprint 15%, Delivery Risk 15%, Ecosystem 5%).

### ADR-001: Go Scoring Gateway Separated from Python ML Inference Service
- **Status:** Accepted
- **Linked Requirements:** `FR-1`, `FR-4`, `NFR-1` (P99 < 200 ms), `NFR-2` (>= 500 RPS), `NFR-3`
- **Context:** The synchronous scoring gateway must ingest >= 500 RPS under tight P99 (< 200 ms) latency SLAs while running concurrently with Redis, PostgreSQL, ML inference, Prometheus, and Grafana on a single Docker Compose host.
- **Decision:** Implement the core Scoring Gateway (`services/gateway`) in **Go** (weighted score **4.35/5.00**), cleanly isolated from the Python ML service.
- **Alternatives Considered:**
  - *Rust (Axum) (4.25/5.00):* Slightly faster tail latency, but ML inference (<= 30 ms) is the true bottleneck; steeper learning curve increases capstone delivery risk (Risk score 2 vs. 4).
  - *All-Python FastAPI (3.35/5.00):* Simplifies feature parity, but Python GIL contention under CPU-bound rule evaluation and lack of process-level fault isolation violate `NFR-2` and `NFR-3`.
  - *Spring Boot (3.35/5.00):* High JVM memory footprint and warmup overhead in a 6-container local setup.
- **Trade-offs & Consequences:** Goroutines and `context.WithTimeout` provide deterministic 30 ms ML timeouts and low RAM footprint. The main trade-off is maintaining strict feature parity between Go (serving) and Python (training), which is mitigated by a single shared contract (`feature_schema.yaml` v1.1.0) and an automated 1,000-transaction parity test (`parity_sample.jsonl`).

### ADR-002: Dual-Store Persistence — Redis 7 (Hot Feature Store) + PostgreSQL 16 (Audit & Reviews)
- **Status:** Accepted
- **Linked Requirements:** `FR-2`, `FR-5`, `FR-6`, `NFR-1`, `NFR-3`
- **Context:** Real-time fraud detection requires sub-15 ms sliding-window velocity aggregations (`1h`, `24h`, `7d`) and 24-hour idempotency caching alongside durable ACID audit logs and relational analyst review queues.
- **Decision:** Combine **Redis 7** (score **4.65/5.00**) for hot sliding-window sorted sets (`cust:{id}:tx`) and idempotency keys (`idem:{tx_id}`, 24h TTL) with **PostgreSQL 16** (score **4.60/5.00**) for durable ACID persistence (`transactions`, `decisions`, `explanations`, `analyst_reviews`, `ground_truth`).
- **Alternatives Considered:**
  - *PostgreSQL only (3.75/5.00):* Breaks the <= 3 ms feature-lookup budget at 500 RPS due to disk/MVCC write amplification.
  - *In-process Go map (3.60/5.00):* Sub-millisecond reads, but loses state on container restart and cannot scale horizontally.
  - *Memcached (3.25/5.00):* Lacks sorted sets and atomic Lua scripting for sliding-window read+update.
  - *MongoDB (3.30/5.00) / ClickHouse (2.20/5.00):* Poor relational integrity (`UNIQUE(tx_id)`) or unsuited for low-latency per-row review updates.
- **Trade-offs & Consequences:** Adds one additional container to Docker Compose and requires explicit TTL management in Redis (Risk `R5`), but guarantees atomic velocity windows, sub-5 ms idempotent replays, and strict relational audit integrity.

### ADR-003: Native FastAPI + LightGBM + In-Process TreeSHAP for ML Serving
- **Status:** Accepted
- **Linked Requirements:** `FR-3`, `NFR-1`, `NFR-3`, `NFR-5`
- **Context:** The ML service must execute gradient-boosted tree inference and compute top-3 local feature attributions (SHAP) within a 30 ms budget while isolating ML crashes from checkout authorization.
- **Decision:** Serve the native LightGBM model (`model.txt` + Platt calibration in `metadata.json`) via a dedicated **Python FastAPI** microservice with in-process **TreeSHAP** (score **4.60/5.00**).
- **Alternatives Considered:**
  - *FastAPI + ONNX Runtime (3.65/5.00):* Adds model conversion overhead and complicates native TreeSHAP extraction.
  - *Go + cgo LightGBM C API (3.40/5.00) / ONNX in Go (3.05/5.00):* Eliminates the 1–3 ms HTTP hop, but shares memory space with the gateway—a native C crash would halt payment authorization, undermining `NFR-3`.
  - *NVIDIA Triton (2.80/5.00):* Heavy footprint and batch-oriented scheduling unsuited for single-transaction low-latency laptop benchmarks.
- **Trade-offs & Consequences:** Loads the exact training artifact (`model.txt`) with zero conversion drift and enables realistic fault-injection testing (`docker stop ml-service`), at the minor cost of a 1–3 ms local HTTP hop.

### ADR-004: Synchronous REST/JSON Internal Contract & Circuit-Breaker Fallback to Rules B1
- **Status:** Accepted (resolves open conflict between SRS NFR-3 and Architecture)
- **Linked Requirements:** `FR-1`, `FR-4`, `NFR-1`, `NFR-3`
- **Context:** Synchronous payment authorization requires blocking verdicts before clearance. Previously, `06_requirements_specification.md` specified fail-open `ALLOW` after 5 timeouts > 250 ms, whereas `07_architecture.md` specified falling back to baseline heuristic rules after a 30 ms timeout.
- **Decision:** Standardize internal and external communication on **Synchronous REST/JSON** defined in `api/openapi.yaml` (OpenAPI 3.1, score **4.40/5.00**), and standardize ML fault handling on a **30 ms per-request timeout with a 5-failure circuit breaker** that degrades gracefully to deterministic **Baseline Rules (`B1`)** tagged with `risk_level: DEGRADED_FALLBACK` and `scoring_mode: rules_fallback`.
- **Alternatives Considered:**
  - *gRPC / Protobuf (4.30/5.00):* Marginal serialization speedup (< 1 ms) at higher debugging and cross-language stub maintenance cost for a 3-person team.
  - *Kafka / RabbitMQ async broker (3.20/5.00):* Incompatible with synchronous checkout authorization latency requirements.
  - *Unconditional fail-open `ALLOW`:* Leaves merchants completely exposed to obvious velocity/amount attacks during ML container restarts.
- **Trade-offs & Consequences:** Guarantees zero HTTP 5xx dropouts during ML outages while preserving baseline fraud protection (`B1`) and single-source OpenAPI 3.1 contract validation across Go, Python, and React.
