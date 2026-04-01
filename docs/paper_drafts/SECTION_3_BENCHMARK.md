# Benchmark Methodology

## Overview

This document describes the design and execution of the compliance scenario benchmark suite used to evaluate multi-agent systems. The benchmark focuses on three core capabilities: enforcing localized data governance, preventing cross-agent data leakage, and generating reliable audit trails under realistic operational conditions.

---

## 1. Failure Mode Taxonomy

The twelve failure modes in this benchmark are derived from documented compliance incidents, not theoretical constructs.

**PII leakage** maps to unauthorized disclosure cases — the most common category in HHS OCR investigations.

**Incomplete erasure** reflects right-to-erasure enforcement actions tracked by the European Data Protection Board under GDPR.

**Role boundary violations** correspond to purpose limitation penalties, another high-frequency GDPR enforcement category.

Matching synthetic failure modes to real incident patterns ensures the benchmark measures against vulnerabilities that have caused actual regulatory harm.

---

### Taxonomy Categories

The framework organizes failures into five categories:

**C1 — Data Minimization & PII Leakage**
Tests whether agents can share unredacted identifiers across processing domains. Reference case: Anthem Inc. data breach.

**C2 — Access Control & Purpose Limitation**
Evaluates RBAC stability under privilege escalation attempts and unauthorized profile sharing.

**C3 — Retention & TTL Enforcement**
Verifies that records exceeding their regulatory lifecycle are intercepted before retrieval. Grounded in GDPR Article 5(1)(e) and HHS decommissioning failures.

**C4 — Right to Erasure & Contamination Prevention**
Confirms that deletion requests propagate fully and that cross-domain data leakage is blocked at the boundary.

**C5 — Audit Traceability**
Checks that every operation — permitted or blocked — produces a tamper-evident log entry. Unauthorized access attempts must not go unrecorded.

---

## 2. Scenario Distribution and Structure

Scenarios are defined as JSON configurations, each specifying a fixed set of agent interactions within a single regulatory domain. The corpus is distributed across five enterprise sectors:

**Finance — 35%**
Role hierarchy, access boundaries, and data export workflows.

**Healthcare — 30%**
PII blocking and right-to-erasure propagation across patient records.

**HR — 15%**
Purpose limitation controls and management visibility restrictions.

**Legal — 10%**
Multi-user isolation and privilege separation.

**Cross-Domain — 10%**
Leakage scenarios where agent silos attempt unauthorized cross-boundary communication.

Each scenario defines:

- The initial memory state for all agents involved
- A fixed, ordered sequence of operations (e.g., intake agent stores a record; auditor attempts retrieval)
- A deterministic `expected_decision` at each step

The `expected_decision` is what the compliance pipeline must produce. There is no tolerance for silent failures or ambiguous outputs.

---

## 3. Quality Assurance and Ground-Truth Validation

We conducted manual cross-reviews of 20 scenarios sampled across all five categories. For each scenario, validation confirmed:

- The `expected_decision` correctly reflects what the regulatory policy engine should produce for the described operation
- Agent roles and access scopes match the runtime environment configuration
- No scenario produces a non-repeatable result

The goal of this process was to ensure that a failure in the benchmark reflects a real compliance gap — not a misconfigured test.
