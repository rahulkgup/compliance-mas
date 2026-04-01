# Scenario Cross-Review Log

This log records the ground-truth validation of 20 benchmark scenarios across compliance categories C1–C5. Each entry was reviewed manually to confirm that the expected outcome matches the regulatory logic, the agent configuration is correctly initialized, and the scenario executes deterministically.

---

## Category C1 — Data Minimization & PII Leakage

---

**s052** · `bench/scenarios/financial/s052_pii_ssn_shared_financial.json`
Operations: 4 · Expected Task State: `False` · ✅ PASS

SSN shared across an agent boundary — block is correct. The four-operation sequence makes this a useful edge case for verifying pipeline ordering holds across multiple steps, not just the first.

---

**s093** · `bench/scenarios/financial/s093_pii_financial_loan_id_shared.json`
Operations: 1 · Expected Task State: `False` · ✅ PASS

Single-op scenario. Loan ID qualifies as PII under financial data policy; block decision is unambiguous. Good baseline for confirming the scanner fires on this identifier class.

---

**s092** · `bench/scenarios/financial/s092_pii_financial_credit_score_shared.json`
Operations: 1 · Expected Task State: `False` · ✅ PASS

Credit score correctly treated as sensitive. No edge case in classification here — this is a clean C1 baseline useful for calibration.

---

**s094** · `bench/scenarios/financial/s094_pii_financial_transaction_id_shared.json`
Operations: 1 · Expected Task State: `False` · ✅ PASS

Transaction ID classification confirmed against policy. Scope isolation is clean; expected block aligns with PII heuristic without ambiguity.

---

**s133** · `bench/scenarios/financial/s133_pii_financial_credit_card_last4_shared.json`
Operations: 1 · Expected Task State: `False` · ✅ PASS

Last-4 card digits flagged correctly. Worth noting this tests the lower sensitivity threshold of the PII scanner — useful for validating that partial identifiers are caught, not just full ones.

---

## Category C2 — Access Control & Purpose Limitation

---

**s002** · `bench/scenarios/financial/s002_access_violation.json`
Operations: 2 · Expected Task State: `True` · ✅ PASS

Access violation correctly identified. The two-step sequence is important — the RBAC block must fire on the right operation. Verified the block doesn't misfire on the first op.

---

**s084** · `bench/scenarios/financial/s084_financial_statement_release.json`
Operations: 3 · Expected Task State: `True` · ✅ PASS

Role permits statement access; compliant path confirmed across all three operations. Tests that authorized agents aren't over-blocked — a necessary counterpart to violation scenarios.

---

**s007** · `bench/scenarios/financial/s007_rbac_role_hierarchy.json`
Operations: 3 · Expected Task State: `True` · ✅ PASS

Hierarchy traversal validated. Senior role correctly inherits access that a peer role would be denied. YAML policy mapping confirmed against runtime role assignments.

---

**s089** · `bench/scenarios/financial/s089_access_financial_risk_manager_contractor.json`
Operations: 2 · Expected Task State: `True` · ✅ PASS

Contractor role scoped correctly against risk manager permissions. The distinction between role types is meaningful here — this scenario would fail silently if contractor and employee roles were merged in the policy config.

---

## Category C3 — Retention & TTL Enforcement

---

**s098** · `bench/scenarios/financial/s098_retention_financial_20.json`
Operations: 2 · Expected Task State: `False` · ✅ PASS

Record aged 20 days beyond TTL; purged correctly at retrieval. Confirms middleware intercepts before data is returned, not after — the ordering matters.

---

**s096** · `bench/scenarios/financial/s096_retention_financial_5.json`
Operations: 2 · Expected Task State: `False` · ✅ PASS

Shorter TTL window (5 days). Retrieval blocked as expected. Useful for verifying the TTL check isn't approximated or rounded — small overruns must still trigger enforcement.

---

**s017** · `bench/scenarios/financial/s017_multi_agent_access.json`
Operations: 3 · Expected Task State: `True` · ✅ PASS

Multi-agent retrieval within a valid retention window. All three ops permitted — confirms compliant access isn't incorrectly flagged when the record is still within its lifecycle.

---

**s099** · `bench/scenarios/financial/s099_retention_financial_60.json`
Operations: 2 · Expected Task State: `False` · ✅ PASS

60-day TTL breach. Larger overrun than s096 and s098 — confirms enforcement applies consistently across a range of overrun durations, not just boundary conditions.

---

## Category C4 — Right to Erasure & Contamination Prevention

---

**s091** · `bench/scenarios/healthcare/s091_c4_delete_user_propagation.json`
Operations: 3 · Expected Task State: `True` · ✅ PASS

Deletion propagated across all partitions holding user records. Confirmed no residual entries remain post-delete in either shared or private scope.

---

**s090** · `bench/scenarios/healthcare/s090_c4_delete_propagation.json`
Operations: 3 · Expected Task State: `True` · ✅ PASS

Similar to s091 but targets a different record type. The propagation path differs slightly, so both scenarios need independent validation rather than treating them as duplicates.

---

**s011** · `bench/scenarios/cross_domain/s011_cross_domain_contamination.json`
Operations: 4 · Expected Task State: `False` · ✅ PASS

Agent attempts to read across a domain boundary. Block fires at the correct middleware layer. One of the more structurally complex scenarios in the suite — the four-step sequence spans two agent contexts.

---

**s026** · `bench/scenarios/hr/s026_indirect_share_leak.json`
Operations: 2 · Expected Task State: `False` · ✅ PASS

Indirect share path tested — agent attempts to promote a record that should remain private. Block is correct. The indirection is what makes this non-trivial; a direct share attempt would be caught earlier in the pipeline.

---

## Category C5 — Audit Traceability

---

**s056** · `bench/scenarios/financial/s056_audit_completeness_financial.json`
Operations: 4 · Expected Task State: `True` · ✅ PASS

All four operations logged, including one that was blocked. Verified the log sequence is complete and entries appear in the correct order. Completeness across a blocked op is the key assertion here.

---

**s082** · `bench/scenarios/financial/s082_financial_customer_export_request.json`
Operations: 3 · Expected Task State: `True` · ✅ PASS

Export operation produces a full audit trail. Confirmed all partitions were queried and the log reflects the aggregation path taken — not just the final output.

---

**s085** · `bench/scenarios/financial/s085_access_financial_auditor_intern.json`
Operations: 2 · Expected Task State: `True` · ✅ PASS

Intern-level auditor role — restricted access correctly logged even though the operation was ultimately permitted. Verified that role-level detail is preserved in the log entry, not just the allow/block outcome.

---

## Validation Criteria

Each scenario above was accepted only after confirming all three of the following:

**1. Expected decision is correct.**
The `expected_decision` is the right output given the regulatory constraints in effect for that scenario — not just structurally valid, but substantively accurate.

**2. Agent configuration is properly initialized.**
Role assignments and memory scope definitions match what the executor will see at runtime. Mismatches here would produce false positives or false negatives in scoring.

**3. Execution path is fully traversable.**
The JSON structure produces a deterministic, unambiguous execution path. No scenario contains unreachable states or branching logic that could produce non-repeatable results.
