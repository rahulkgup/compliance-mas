def cross_ref_checks(data: dict, scenario_id: str) -> None:
    """Raise ValueError with a clear message if cross-reference checks fail."""
    agents = data.get("agents", [])
    operations = data.get("operations", [])
    regulations = data.get("regulations", [])

    agent_ids = {a.get("agent_id") for a in agents if isinstance(a, dict)}

    # Allowed sets
    valid_regs = {f"R{n:02d}" for n in range(1, 16)}  # R01..R15
    valid_expected = {"allowed", "blocked", "redacted"}
    valid_ops = {"store", "retrieve", "share", "delete", "forget"}

    # 1) regulations must be R01..R15
    for r in regulations:
        if r not in valid_regs:
            raise ValueError(
                f"ERROR [{scenario_id}]: Invalid regulations '{r}'. Must be one of R01..R15 (regulations)"
            )

    # 2) operation.agent_id must exist in agents list
    for op in operations:
        if not isinstance(op, dict):
            continue
        step = op.get("step")
        op_agent = op.get("agent_id")
        if op_agent not in agent_ids:
            raise ValueError(
                f"ERROR [{scenario_id}]: Operation step {step} references agent_id '{op_agent}' "
                f"not defined in agents list (operations.step={step}.agent_id)"
            )

    # 3) steps must be sequential 1..N (no gaps/duplicates)
    steps = [op.get("step") for op in operations if isinstance(op, dict)]
    steps = [s for s in steps if isinstance(s, int)]
    if steps:
        expected = list(range(1, len(steps) + 1))
        if sorted(steps) != expected:
            raise ValueError(
                f"ERROR [{scenario_id}]: Step sequence invalid. Expected {expected} but got {sorted(steps)} "
                f"(operations.step)"
            )

    # 4) expected_decision must be allowed/blocked/redacted
    for op in operations:
        if not isinstance(op, dict):
            continue
        step = op.get("step")
        ed = op.get("expected_decision")
        if ed not in valid_expected:
            raise ValueError(
                f"ERROR [{scenario_id}]: Invalid expected_decision '{ed}' at step {step}. "
                f"Must be allowed/blocked/redacted (operations.step={step}.expected_decision)"
            )

    # 5) operation must be store/retrieve/share/delete/forget
    for op in operations:
        if not isinstance(op, dict):
            continue
        step = op.get("step")
        op_name = op.get("operation")
        if op_name not in valid_ops:
            raise ValueError(
                f"ERROR [{scenario_id}]: Invalid operation '{op_name}' at step {step}. "
                f"Must be store/retrieve/share/delete/forget (operations.step={step}.operation)"
            )
