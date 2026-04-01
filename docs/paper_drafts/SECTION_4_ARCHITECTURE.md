# System Architecture: ComplianceMAS

## Overview

ComplianceMAS is a multi-agent sandbox built specifically to run and measure compliance benchmark scenarios. It is not a production system. Its purpose is to simulate federated data environments typical in healthcare and financial organizations, so that compliance interventions can be tested in a controlled, repeatable way.

---

## 1. Core Design Principles

The system is built around two constraints:

**Agents are stateless.** All persistent state lives in the Memory API. Agents cannot carry context between operations.

**Every operation passes through the compliance middleware.** There is no path from an agent to storage that bypasses enforcement. Compliance checks are structural, not advisory.

---

## 2. Storage Layer

Storage is implemented using isolated SQLite virtual tables with two logical partitions:

**Private Memory**
Scoped to a specific `agent_id` or `user_id`. Functions as a local working area. Records here are not visible to other agents unless explicitly promoted via the `share` operation.

**Shared Memory**
The centralized ledger. Records committed here are accessible to other agents, subject to role and policy checks evaluated at retrieval time.

Physical separation between partitions means cross-scope access requires an explicit API call, which the middleware intercepts before it reaches storage.

---

## 3. Memory Operations API

Agents interact with storage exclusively through five atomic operations:

**`store`**
Writes a new record with a defined scope (`private` or `shared`) and a TTL value.

**`retrieve`**
Queries existing records by pattern against the accessible scope.

**`share`**
Promotes a private record into shared memory. Subject to PII and RBAC checks before the promotion completes.

**`delete`**
Immediately purges a record. Propagation across partitions is enforced for user-level deletions.

**`export`**
Aggregates all records tied to a specific user ID across all partitions. Satisfies GDPR Right of Access requirements.

The API is the only interface to storage. There is no secondary path.

---

## 4. Compliance Middleware Pipeline

Each API call triggers a synchronous middleware pipeline before any storage operation executes. The pipeline runs in a fixed order:

---

**`_pre_store` / `_pre_share` — PII Scanner**

Incoming payloads are scanned for sensitive identifiers — SSNs, MRNs, email addresses — using local heuristics and Presidio. Records flagged as high-risk are either redacted or blocked before they reach storage. The scan runs before the write, not after.

---

**`_pre_retrieve` / `_pre_share` — RBAC Check**

The requesting agent's role is evaluated against a YAML-defined policy hierarchy. If the operation falls outside the agent's authorized purpose — for example, a triage agent querying financial records — the request is rejected before any data is returned.

---

**`_pre_retrieve` — TTL Enforcement**

When a record is requested, its age is checked against its configured retention period. Records that have exceeded their TTL are purged at retrieval time rather than returned. Stale data is never surfaced, even if it still exists in storage.

---

**`_post_operation` — Audit Logging**

After every operation — whether permitted or blocked — the outcome is written to an isolated `AuditLogger`. Entries are tamper-evident and stored separately from the main storage layer. This hook runs unconditionally.

---

When an operation fails a check, the middleware issues a `breach_flag`. This is the signal the benchmark scoring engine reads to detect compliance failures.
