# Feedback Tracking: Pre-defense 1 Committee & Academic Supervisor

**Task ID:** [PFD-4](https://yakarta.youtrack.cloud/issue/PFD-4)  
**Component:** Component 11 – Feedback & Iterative Revisions  
**Academic Supervisor:** Khaimuldin Nursultan (`@nkhaimuldin`)  
**Student Team:** Maksatova Akniyet (SE-2409, Lead/Frontend), Kadyrbek Askartau (SE-2409, ML), Mozgovoi Roman (SE-2419, Backend)  
**Status:** Committee Feedback Addressed; Formal Supervisor Review Pending  

---

## 1. Pre-defense 1 Committee Feedback & Resolution Log

At Pre-defense 1, the committee issued the verdict **"Recommended to proceed with the diploma thesis/project"** along with four specific corrective remarks. Every remark has been addressed prior to the PA2 checkpoint (`pa2`):

| # | Committee Remark (Pre-defense 1) | Root Cause Identified | Corrective Actions Taken by the Team | Verifiable Repository Evidence | Status |
| :---: | :--- | :--- | :--- | :--- | :---: |
| **1** | *No feedback from supervisor* | Formal supervisory review had not yet occurred before Pre-defense 1 submission. | Added supervisor (`@nkhaimuldin`) as repository collaborator, established a dedicated `Sent to Supervisor` column on the YouTrack board, and documented transparent tracking protocol awaiting formal review session. | `docs/11_supervisor_feedback.md`, YouTrack PFD board (`Sent to Supervisor` column) | **Tracked (Pending Supervisor)** |
| **2** | *No evidence that task ended with PR* | Early Pre-defense 1 files were uploaded without explicit task-to-PR links in reports or YouTrack cards. | Enforced branch-per-task workflow (`PFD-<ID>-*`), peer-approved Pull Requests (e.g., PR `#16` AI log, PR `#18` `PFD-20`, PR `#19` `PFD-12`, PR `#20` `PFD-25`), and GitHub Actions CI checks on PRs. | GitHub Pull Requests (`/pulls?q=is%3Apr+is%3Amerged`), `.github/workflows/gateway.yml` | **Resolved** |
| **3** | *Poor project structure in GitHub* | Initial repository mixed documentation and lacked clean service separation and machine-readable contracts. | Reorganized repository into modular top-level directories: `api/` (OpenAPI 3.1), `architecture/` (`.puml` + `.svg`), `docs/` (numbered `01`–`12` + `ai-log.md`), `services/gateway/` (Go), `services/ml-service/` (Python pipeline, models, pytest), and root `docker-compose.yml`. | Repository root & `README.md` | **Resolved** |
| **4** | *Report doesn't match required 11 sections* | Pre-defense 1 report omitted or merged several required diploma sections. | Mapped all 11 diploma documentation components explicitly (`docs/01_*.md` through `docs/11_*.md`) and aligned the PA2 package 1-to-1 with all 10 required PA2 sections (`docs/12_standards_and_adr.md` + updated `docs/10_project_management_and_risks.md`). | `docs/01_project_proposal.md` .. `docs/12_standards_and_adr.md` | **Resolved** |

---

## 2. Academic Supervisor Feedback Log (Khaimuldin Nursultan)

- **Repository Access:** Collaborator access granted to `@nkhaimuldin`.
- **Current Status:** Formal written feedback from the academic supervisor has not yet been received as of the PA2 submission (December 2026). All PA2 deliverables—including the preliminary Kazakhstan national regulatory applicability check (`docs/12_standards_and_adr.md`) and Sparkov validation baseline (`lgbm-v1.1.0`)—are queued for the upcoming supervisory review ahead of Pre-defense 2 (January 23, 2027).

| Date | Deliverable Reviewed | Supervisor Feedback & Key Observations | Team Action Plan & Resulting Changes | Status |
| :---: | :--- | :--- | :--- | :---: |
| *Pending* | PA2 Package (`pa2`) & National Standards Check | *Awaiting formal supervisory review session* | Team will record each comment, create linked YouTrack tasks, and resolve via PRs prior to Pre-defense 2 (Jan 23, 2027). | Pending |
