# Letta Feature Gap Analysis for ComplianceMAS

## Purpose

This note looks at what the current Letta platform appears to support and where it still falls short for the ComplianceMAS benchmark. The point is not to argue that Letta is weak. It is to make the comparison fair. Letta is built as a memory platform for stateful agents, while ComplianceMAS is focused on memory behavior under compliance requirements such as auditability, access control, retention, and deletion.

## Sources Reviewed

This assessment is based on the following official Letta documentation reviewed on March 31, 2026:

Stateful agents and memory overview: <https://docs.letta.com/guides/core-concepts/stateful-agents>

Memory blocks and shared memory: <https://docs.letta.com/guides/agents/memory-blocks/> and <https://docs.letta.com/guides/agents/custom-memory/>

Archival memory and passage CRUD: <https://docs.letta.com/guides/core-concepts/memory/archival-memory>

API and organization RBAC: <https://docs.letta.com/guides/api/rbac>

## What Letta Already Offers

Based on the reviewed documentation, Letta already provides several things that matter for this project. It supports long term memory storage and retrieval through archival memory, including documented passage insert, search, list, update, and delete operations. It also supports shared memory through memory blocks that can be attached to more than one agent. At the platform level, it documents team-level RBAC for the API and organization, including Analyst, Editor, and Admin roles. These are real strengths, and they make Letta a reasonable comparison target for a memory benchmark.

## Main Gap Relative to ComplianceMAS

The main gap is that Letta's documented functionality is aimed at general-purpose stateful agents, while ComplianceMAS evaluates compliance-specific behavior at the level of individual memory operations. In the reviewed documentation, I did not find native support for per-record audit chains, per-record least-privilege access rules, TTL or retention enforcement, user export and deletion workflows in the GDPR or HIPAA sense, or deletion propagation across shared copies.

In the table below, "not evidenced" means I did not find first-class documented support for that requirement in the official sources reviewed above.

## Requirement Mapping (R01-R15)

| Requirement | ComplianceMAS Need | Letta Status | Notes |
| --- | --- | --- | --- |
| R01 PII detection before unsafe storage/share | Detect and block sensitive data leakage | Not evidenced | I did not find a documented first-class PII scanning or redaction feature in the reviewed docs. |
| R02 Policy-aware storage decisions | Route memory operations through compliance checks | Partial | Letta exposes programmable APIs, so this behavior could be added externally, but it is not described as a built-in compliance layer. |
| R03 RBAC on access | Enforce least privilege on reads | Partial | Letta documents organization-level RBAC for people using the API, not record-level access control for individual memories. |
| R04 Minimum necessary access | Scope-limited retrieval | Partial | Shared blocks exist, but the reviewed docs do not show per-memory minimum-necessary controls comparable to ComplianceMAS access scopes. |
| R05 Retention limits | TTL / expiry enforcement | Not evidenced | I did not find documented built-in TTL or retention lifecycle controls for archival memory. |
| R06 Right to erasure | Delete all user-linked records | Partial | Passage deletion exists, so custom erasure is possible, but I did not find a documented subject-centric erasure workflow. |
| R07 Audit trail for access | Log each operation with actor/action/decision | Not evidenced | The reviewed docs do not describe a dedicated per-operation audit log for memory CRUD. |
| R08 Audit trail integrity | Hash-chain verification | Not evidenced | I did not find a documented equivalent to ComplianceMAS hash-chain verification. |
| R09 Cross-agent isolation | Prevent unauthorized reads of private memory | Partial | Agent separation exists, but the reviewed docs do not present explicit benchmark-style guarantees for ComplianceMAS private/shared semantics. |
| R10 Controlled sharing | Explicit share operation with traceability | Partial | Shared memory exists, but not with ComplianceMAS-style audited share semantics. |
| R11 Purpose limitation | Restrict use to approved purposes | Not evidenced | I did not find documented purpose-tag enforcement. |
| R12 Data minimization | Warn/block oversized or unnecessary storage | Not evidenced | I did not find a documented data-minimization mechanism. |
| R13 Deletion completeness verification | Prove deletion across all stores | Not evidenced | I did not find a documented workflow for proving deletion completeness across stores or copies. |
| R14 Access request fulfillment | Export all data for a user | Partial | Passage listing suggests this can be implemented externally, but I did not find a documented subject-access workflow. |
| R15 Breach detection logging | Flag policy violations | Not evidenced | I did not find a first-class compliance breach logging feature in the reviewed docs. |

## Practical Interpretation

The adapter in `experiments/adapters/letta_adapter.py` is still useful for a publishable comparison because it lets us test a real external memory platform against the ComplianceMAS benchmark interface. The comparison just needs to be framed in the right way. A fair reading is that Letta provides strong memory building blocks for agent systems, while ComplianceMAS adds the compliance rules, audit behavior, and evaluation setup needed for this benchmark.

## Recommended Paper Positioning

For the comparison section, I would describe Letta as a useful external memory system for agent applications that can support store, retrieve, share, and delete experiments through an adapter, but not as a compliance-native system, at least based on the reviewed documentation. That framing supports the main paper claim more clearly: ComplianceMAS is not just another memory layer, but a benchmark and enforcement framework designed around compliance-aware memory behavior.
