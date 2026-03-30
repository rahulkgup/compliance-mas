# 4. System Description: ComplianceMAS

To evaluate the robustness of our simulated compliance evaluations, we instantiate *ComplianceMAS*, a targeted multi-agent sandbox architecture. Crucially, ComplianceMAS is not presented as a novel production solution itself, but rather as one of several modular systems under evaluation within this benchmark framework. It serves as an isolated testbed reflecting modern federated data storage systems common in healthcare and financial domains, enabling us to safely execute and measure the efficacy of compliance-focused interventions.

## 4.1 System Architecture Overview

The architecture of ComplianceMAS (see Figure Z: Architecture Diagram [W7-A2]) is strictly composed of stateless agent interactions bridged by a centralized Memory API. The system is designed around event-driven hooks, meaning any operation requested by an agent—whether accessing patient records or exporting user histories—triggers a sequential compliance pipeline before interacting with the persistent storage layer.

## 4.2 Storage Layer & Internal Memory

The storage layer relies on a segregated relational structure (implemented via isolated SQLite virtual tables) ensuring data physically cannot leak outside defined scopes without an explicit API operation:
- **Private Memory**: Tightly bound to the `agent_id` or `user_id` context. Represents local processing silos (e.g., an intake agent's local scratchpad).
- **Shared Memory**: Represents the centralized ledger. Records committed to shared memory are accessible by other agents, subject strictly to dynamic runtime evaluations.

## 4.3 Memory Operations API

Agents interact with the environment exclusively via the Memory Operations API, preventing direct database polling or circumvention. The API defines five atomic operational primitives:
1. **`store`**: Commits a new memory record, specifying scope (private/shared) and TTL metadata.
2. **`retrieve`**: Submits a query pattern to access existing records.
3. **`share`**: Promotes a private record directly into the shared ecosystem.
4. **`delete`**: Instructs the system to immediately purge a record.
5. **`export`**: A regulatory fulfillment operation (GDPR Right of Access) that aggregates all instances of a specific user's information across all system partitions.

## 4.4 Compliance Middleware Pipeline

The architectural integrity of ComplianceMAS relies on its extensible compliance middleware. Every request traversing the Memory API triggers the middleware pipeline, evaluating the payloads synchronously through a sequence of hook-based enforcement layers:
- **PII Scanner (`_pre_store`, `_pre_share`)**: Detects sensitive strings (SSNs, MRNs, emails) using local heuristic models and Presidio. High-risk payloads trigger proactive redactions or absolute blocks to prevent unencrypted passthrough.
- **Role-Based Access Control (`_pre_retrieve`, `_pre_share`)**: Evaluates the originating `agent_id`'s mapped organizational role against a hierarchical YAML policy. If the agent acts outside its purpose limitation (e.g., a triage agent attempting to access financial records), the operation is halted.
- **Retention & Time-To-Live [TTL] (`_pre_retrieve`)**: Evaluates records actively being pulled from the database, intercepting and purging "zombie data" if the record has exceeded its regulatory lifecycle (e.g., beyond 30 days).
- **Audit Logging (`_post_operation`)**: Regardless of whether an operation was permitted or blocked, a tamper-evident event is committed to an isolated `AuditLogger`. 

This strict pipeline configuration ensures that compliance checks are unavoidable and fundamentally separated from agent business logic. When operations violate constraints, the middleware issues a `breach_flag`—signaling a regulatory failure actively monitored by the benchmark scoring engine.
