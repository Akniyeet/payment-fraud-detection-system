# Project Management, Weekly Plan, Effort Estimate, and Risk Register

**Task ID:** PFD-3 (Updated for PA2)  
**Component:** Component 10 – Project Plan, Effort Estimate, Governance, and Risk Register  
**Author:** Maksatova Akniyet (Team Lead / Frontend Developer, SE-2409)  
**Contributors:** Kadyrbek Askartau (ML Developer, SE-2409), Mozgovoi Roman (Backend Developer, SE-2419)  
**Status:** Updated & Synchronized for PA2 (`pa2`)  

---

## 1. Governance, Team Allocation & Submission Scope

- **Academic Supervisor:** Khaimuldin Nursultan (`@nkhaimuldin`)
- **YouTrack Agile Board:** [Yakarta YouTrack – Payment Fraud Detection System (PFD)](https://yakarta.youtrack.cloud/projects/PFD)
- **GitHub Repository:** `https://github.com/Akniyeet/payment-fraud-detection-system`

| Student Name | Group | Role | Core Scope & Ownership |
| :--- | :---: | :--- | :--- |
| **Maksatova Akniyet** | SE-2409 | Team Lead / Frontend Developer | Project scope, SRS, OpenAPI 3.1 & behavioral diagrams (`PFD-20`), UX prototype & React analyst dashboard (`PFD-11`, `PFD-29`), governance, effort/risk register, and PR reviews. |
| **Kadyrbek Askartau** | SE-2409 | ML Developer | Temporal dataset pipeline & leakage checks (`PFD-24`), LightGBM training & B1 benchmark (`PFD-25`), FastAPI inference + TreeSHAP (`PFD-26`), Docker/parity integration (`PFD-27`), verification & IEEE-CIS evaluation. |
| **Mozgovoi Roman** | SE-2419 | Backend Developer | Literature review (`PFD-5`), tech benchmarks (`PFD-8`), C4 architecture (`PFD-10`), Go Gateway skeleton & Docker Compose (`PFD-12`), scoring API (`PFD-13`), idempotency (`PFD-14`), Redis sliding windows (`PFD-15`), rules engine (`PFD-16`), Postgres/SSE & k6 load testing. |

*Note on PA2 LMS Submissions:* Maksatova Akniyet and Kadyrbek Askartau are enrolled in the same Capstone instructor group (**SE-2409**) and defend together; Mozgovoi Roman is enrolled in **SE-2419** and submits/defends his backend portion to his own instructor while sharing the single team repository.

### Git Branching, PR Review & Tagging Rules
1. **Branch-per-Task:** All work is developed in isolated branches (`PFD-<ID>-<short-name>`). Direct pushes to `main` are avoided.
2. **Peer Review:** Every Pull Request requires at least one teammate approval before merging into `main`, providing verifiable task-to-PR traceability.
3. **Immutable Release Tags:** `pa1` (Dec 2026), `pa2` (Dec 2026), `pre-defense-2` (23 Jan 2027), and `final-defense` (May 2027). Submitted tags are never moved.

---

## 2. Prioritized Product Backlog & Effort Estimate

Effort estimates use **Story Points (SP)** and **Person-Hours (h)** based on a sustainable student velocity of ~10–12 h/week per developer (~30–36 team h/week).

| Priority | Task ID | Work Package / Deliverable | Linked Req. | Acceptance Test | Owner | Est. (h) | SP | Status |
| :---: | :---: | :--- | :--- | :---: | :--- | :---: | :---: | :---: |
| P0 | PFD-1..11 | PA1 / Pre-defense 1 docs, SRS, C4 diagrams, UX HTML, Evaluation plan | FR-1..8, NFR-1..5 | Doc review | All (Team) | 72 h | 24 | **Done** |
| P0 | PFD-20 | OpenAPI 3.1 contract, Sequence & State diagrams, doc sync | FR-1, FR-4, NFR-3 | Swagger 3.1 check | Akniyet | 14 h | 5 | **Done** |
| P0 | PFD-24 | Leakage-free 70/15/15 temporal dataset pipeline & parity sample | FR-2, FR-3, NFR-4 | `pytest` (15 tests) | Askartau | 22 h | 8 | **Done** |
| P0 | PFD-25 | Baseline LightGBM (`lgbm-v1.1.0`) training & B1 comparison (val) | FR-3, FR-4 | `pytest` (7 tests) | Askartau | 20 h | 8 | **Done** |
| P0 | PFD-12 | Go Gateway skeleton (`chi`, `slog`, `/healthz`) & Docker Compose CI | FR-1, NFR-2 | `go test -race` + CI | Roman | 12 h | 5 | **In Test / Merged** |
| P0 | PFD-18 | ML–Backend feature/API contract sync (`feature_schema.yaml` v1.1.0) | FR-2, FR-3 | Contract test | Roman / Askartau | 8 h | 3 | **In Progress** |
| P0 | PFD-26 | FastAPI ML inference microservice (LightGBM + TreeSHAP top-3) | FR-3, NFR-5 | API & latency test | Askartau | 20 h | 8 | **In Progress** |
| P0 | PFD-27 | ML Docker Compose integration & 1,000-tx Go/Python feature parity | FR-2, FR-3 | Parity <= 0.01% | Askartau | 16 h | 5 | **In Progress** |
| P0 | PFD-13 | Go scoring endpoint `POST /api/v1/transactions/score` + validation | FR-1 | AT-01 (HTTP 400/200) | Roman | 14 h | 5 | **To Do** |
| P0 | PFD-14 | Redis idempotency cache via `X-Idempotency-Key` (24h TTL) | NFR-3 | AT-07 (< 5 ms replay) | Roman | 10 h | 3 | **To Do** |
| P0 | PFD-15 | Redis sliding-window feature store (`1h/24h/7d`, `24h spend`, geo) | FR-2 | AT-02 (< 15 ms) | Roman | 20 h | 8 | **To Do** |
| P0 | PFD-16 | Heuristic baseline rules engine (`B1`) + tri-tier routing + CB | FR-4, NFR-3 | AT-04, AT-07 | Roman | 18 h | 5 | **To Do** |
| P1 | PFD-28 | PostgreSQL persistence (`transactions`, `decisions`, `reviews`, audit) | FR-5, FR-6 | AT-09 (Audit test) | Roman | 16 h | 5 | **Planned** |
| P1 | PFD-29 | React + TypeScript Analyst Triage Dashboard (Feed, SHAP, Overrides) | FR-5, NFR-5 | AT-10 (E2E test) | Akniyet | 34 h | 13 | **Planned** |
| P1 | PFD-30 | IEEE-CIS offline evaluation + Hybrid `M2` (Rules + LightGBM) tuning | FR-3, E1–E7 | AT-03 (PR-AUC>=0.85) | Askartau | 24 h | 8 | **Planned** |
| P1 | PFD-31 | k6 load tests (500 RPS / 15 min), fault injection & Prometheus/Grafana | NFR-1, NFR-2, NFR-3 | AT-05, AT-06, AT-07 | Roman / Akniyet | 26 h | 8 | **Planned** |
| P1 | PFD-32 | Security regex PAN/CVV audit, SHAP manual 50-case review & final thesis | NFR-4, NFR-5 | AT-08, AT-11 | All (Team) | 30 h | 10 | **Planned** |
| **Total** | | **Full Project Scope (PA1 through Capstone Completion)** | | | **3 Developers** | **376 h** | **131** | |

---

## 3. Weekly Project Plan (Capstone Course: Weeks 4–15, Dec 2026 – Mar 2027)

*Key Academic Checkpoints:* **PA2 (Week 4, late Dec 2026)** | **Pre-defense 2 (Week 7, Jan 23, 2027)** | **Capstone Course Completion (Week 15, end of Mar 2027)** | **Final Diploma Defense (est. late May 2027)**.

| Week | Dates | Sprint | Planned Weekly Deliverables & Milestones | Owners | Key Dependency |
| :---: | :--- | :---: | :--- | :--- | :--- |
| **W4** | Dec 28 – Jan 3 | S003 | **Milestone: PA2 Submission (`pa2` tag).** Sync `openapi.yaml` to `feature_schema.yaml` v1.1.0 (`PFD-18`); finalize `PFD-12` CI; build FastAPI `/predict` skeleton (`PFD-26`). | Akniyet, Askartau, Roman | `PFD-20`, `PFD-24`, `PFD-25` |
| **W5** | Jan 4 – Jan 10 | S004 | Complete Go scoring endpoint (`PFD-13`) & Redis idempotency (`PFD-14`); complete FastAPI LightGBM + TreeSHAP (`PFD-26`); scaffold React + TS frontend shell (`PFD-29`). | Roman, Askartau, Akniyet | `PFD-12`, `PFD-18` |
| **W6** | Jan 11 – Jan 17 | S004 | Implement Redis sliding-window Lua scripts (`PFD-15`) & B1 rules + 30 ms circuit breaker (`PFD-16`); run 1,000-tx Go/Python parity check (`PFD-27`); wire React Live Feed to API. | Roman, Askartau, Akniyet | `PFD-13`, `PFD-26` |
| **W7** | Jan 18 – Jan 24 | S004 | **Milestone: Pre-defense 2 (Jan 23, 2027, tag `pre-defense-2`).** End-to-end Docker Compose demo (Go + Redis + FastAPI + PG), supervisor feedback check-in, freeze integration baseline. | All (Team) | `PFD-15`, `PFD-16`, `PFD-27` |
| **W8** | Jan 25 – Jan 31 | S005 | PostgreSQL persistence (`PFD-28`: `transactions`, `decisions`, `analyst_reviews`, audit log); connect React Case Review & SHAP panels (`PFD-29`). | Roman, Akniyet | `PFD-16` |
| **W9** | Feb 1 – Feb 7 | S005 | Implement analyst triage overrides (`POST /api/v1/reviews/{tx_id}/decision`) & 409 Conflict guard; run IEEE-CIS dataset preprocessing & validation (`PFD-30`). | Akniyet, Roman, Askartau | `PFD-28`, `PFD-24` |
| **W10** | Feb 8 – Feb 14 | S005 | Implement Logistic Regression baseline (`B2`) & Hybrid Rules+LightGBM (`M2`) on validation (`PFD-30`); complete React KPI/Stats tab & ML outage indicator (`PFD-29`). | Askartau, Akniyet | `PFD-25`, `PFD-28` |
| **W11** | Feb 15 – Feb 21 | S006 | Add Prometheus `/metrics` exporters & Grafana dashboards; build Go transaction replay Generator + attack injection scripts (`PFD-31`). | Roman, Akniyet | `PFD-28`, `PFD-29` |
| **W12** | Feb 22 – Feb 28 | S006 | **Milestone: Intermediate Integration Check.** Execute first k6 load tests (100/500/1000 RPS) & optimize latency bottlenecks if P99 > 200 ms (`PFD-31`). | Roman, Askartau, Akniyet | `PFD-31` |
| **W13** | Mar 1 – Mar 7 | S006 | Execute 15-minute 500 RPS sustained load test (`NFR-2`), `docker stop` circuit-breaker fault test (`NFR-3`), and regex PAN/CVV security audit (`NFR-4`). | Roman, Akniyet | W12 load tuning |
| **W14** | Mar 8 – Mar 14 | S007 | Unlock held-out test splits (Sparkov + IEEE-CIS) for final `B0–B2` vs `M1–M2` experiments with 95% bootstrap CIs (`PFD-30`); manual faithfulness audit of 50 SHAP cases (`PFD-32`). | Askartau, Akniyet | Frozen models & rules |
| **W15** | Mar 15 – Mar 29 | S007 | **Milestone: Capstone Course Completion (end of Mar 2027).** Compile final evaluation tables/charts, complete Capstone deliverables, code freeze, and supervisor review. | All (Team) | W14 results |
| **Post** | Apr – May 2027 | Thesis | Final diploma thesis write-up, Pre-defense 3 polish, live defense demo rehearsal, and **Final Diploma Defense (est. late May 2027)**. | All (Team) | W15 completion |

---

## 4. Technical Dependencies & Critical Path

```text
[PFD-12: Go Gateway] -> [PFD-13/14: Score API & Idempotency] -> [PFD-15: Redis Windows]
                                                                       |
[PFD-24: Data Pipeline] -> [PFD-25: LightGBM] -> [PFD-26: FastAPI] ----+-> [PFD-27: Parity Check]
                                                                               |
                                            [PFD-16: B1 Rules & Circuit Breaker] -> [PFD-28: PostgreSQL]
                                                                                        |
                                                  [PFD-29: React UI] + [PFD-31: k6 Load & Fault Tests]
```

**Critical Path:** `PFD-12 -> PFD-13 -> PFD-15 -> PFD-27 -> PFD-16 -> PFD-28 -> PFD-31` (latency/fault benchmarks). Any delay > 4 days on `PFD-15` or `PFD-26` directly impacts the January 23 Pre-defense 2 demo.

---

## 5. Qualitative & Quantitative Risk Register (Including Financial Risks)

*Cost Basis:* Student engineering rework is conservatively valued at **$15/hour** (junior developer benchmark equivalent) alongside direct cloud/API infrastructure expenses (USD). **EMV (Expected Monetary Value) = Probability × Cost Estimate.**

| ID | Category | Risk Description | Prob. | Impact | Cost Est. | EMV | Owner | Mitigation & Contingency Response |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| **R1** | ML / Data | **Severe Class Imbalance (<1% fraud)** degrades recall or inflates false alarms. | 40% | High | $300 (20 h) | $120 | Askartau | Optimize PR-AUC & Recall@FPR<=1%; use `scale_pos_weight` (`sqrt`) and Platt calibration (validated on Sparkov: PR-AUC 0.9455). *Contingency:* Tune thresholds on validation split. |
| **R2** | Performance | **Inference Latency SLA Breach (P99 > 200 ms)** at 500 RPS due to Python GIL or SHAP overhead. | 35% | High | $360 (24 h) | $126 | Roman / Askartau | Partition latency budget (Redis <= 15 ms, ML <= 30 ms); run multi-worker Uvicorn; compute TreeSHAP only when score >= 0.35. *Contingency:* Switch model runtime to ONNX or limit tree depth. |
| **R3** | Reliability | **ML Microservice Crash / Timeout** halts synchronous checkout authorization. | 30% | High | $180 (12 h) | $54 | Roman | Enforce 30 ms `context.WithTimeout` + 5-failure circuit breaker degrading to `B1` rules (`DEGRADED_FALLBACK`). *Contingency:* Verified via `docker stop` fault test in k6. |
| **R4** | ML / Data | **Temporal Data Leakage / Train-Serve Feature Skew** invalidates experimental claims. | 25% | Critical | $450 (30 h) | $113 | Askartau | Enforce chronological 70/15/15 split (`max(train) < min(val) < min(test)`) with automated `checks.py` and 1,000-tx Go/Python parity test (`<= 0.01%` diff). *Contingency:* Rebuild versioned dataset artifacts. |
| **R5** | Infra | **Redis Memory Exhaustion** during high-velocity 15-min replay benchmarks. | 25% | Medium | $120 (8 h) | $30 | Roman | Apply strict 7-day TTLs on `cust:{id}:tx` zsets and 24h TTL on `idem:{tx_id}`; set `maxmemory` policy in Docker Compose. *Contingency:* Prune old window entries via Lua `ZREMRANGEBYSCORE`. |
| **R6** | **Financial** | **Cloud / LLM API Cost Overrun** if external commercial LLM APIs are called on bulk replay traffic for analyst explanations. | 30% | Medium | **$150** (API fees) | **$45** | Akniyet | Cap cloud LLM usage strictly to manual demo/triage requests; default bulk runs to deterministic local templates or local Ollama ($0 variable cost). *Contingency:* Hard API spending limit ($20/month) + template fallback. |
| **R7** | **Financial** | **Local Hardware Bottleneck Requiring Paid Cloud VM Rental** to execute 500 RPS k6 load benchmarks or IEEE-CIS training. | 35% | Medium | **$120** (cloud VM + 4 h setup) | **$42** | Roman | Design all 6 containers with low RAM footprint (Go gateway + LightGBM on 2 CPU cores takes ~4 min). *Contingency:* Provision short-lived spot VM (e.g., 4 vCPU / 16 GB RAM for ~20 hours, <$25) using student cloud credits. |
| **R8** | **Financial / Business** | **Scope Creep or Delayed Pre-Defense Integration** causing rework cost & simulated production financial loss (false-decline friction vs. missed fraud chargebacks). | 40% | High | **$480** (32 h rework) | **$192** | Akniyet | Enforce MoSCoW scope (`FR-7` Could, `FR-8` Won't); run weekly YouTrack sprint checks; track Prevented Loss % (`91.94%` vs `77.55%` on Sparkov val) to quantify business ROI. *Contingency:* Freeze non-critical UI extras 1 week before Jan 23. |

**Total Quantified Risk Exposure (Sum of EMV):** **$722** (approx. 40 engineering hours + $150–$270 potential direct infra/API contingency, kept to **$0 actual cash spend** via local Docker + open-source stack under normal execution).

---

## 6. Activity Traceability Protocol

1. Every engineering task is logged in YouTrack (`PFD-<ID>`) with priority, assignee, linked `FR`/`NFR`, and acceptance criteria.
2. Developers work in task-named Git branches (`PFD-<ID>-<slug>`) and open Pull Requests linking the task ID.
3. GitHub Actions CI (`gateway.yml`) automatically runs `gofmt`, `go vet`, `go test -race`, and Docker Compose health checks on every PR.
4. Tasks move to `Done` only after peer review approval and merge into `main`.
