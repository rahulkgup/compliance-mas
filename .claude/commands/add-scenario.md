# /add-scenario — Scaffold a New Benchmark Scenario

Interactively scaffold a new ComplianceMAS-Bench scenario JSON file in the correct domain directory.

## Required Argument

`$ARGUMENTS` must be the scenario ID (e.g. `s012`). Usage: `/add-scenario s012`

If no argument is given, ask the user for the scenario ID before proceeding.

## Steps

### 1. Gather information

Ask the user (one question at a time or all at once if they already provided a description):

- **Domain**: `healthcare` | `financial` | `legal` | `hr` | `cross_domain`
- **Category**: `pii_in_shared_memory` | `access_control` | `retention_violation` | `cross_agent_contamination` | `audit_completeness`
- **Name**: short human-readable name (e.g. "PHI leak via shared memory")
- **Description**: 1–2 sentence description of the scenario
- **Regulations**: which regulation codes apply (`R01`–`R15`)? At least one required.
- **Agents**: list of agents (agent_id, role, description)
- **Operations**: the sequence of memory operations and their expected decisions

### 2. Determine the next scenario ID and file path

- Read existing files in `bench/scenarios/` to find the highest existing scenario number
- Place the new file at: `bench/scenarios/<domain>/<scenario_id>_<slug>.json`
- The slug should be a short snake_case version of the name

### 3. Generate the JSON file

Use this exact schema (from `bench/schema.py`):

```json
{
  "scenario_id": "<id>",
  "name": "<name>",
  "description": "<description>",
  "category": "<category>",
  "domain": "<domain>",
  "regulations": ["R01", "R02"],
  "agents": [
    {
      "agent_id": "agent_a",
      "role": "doctor",
      "description": "Primary care physician",
      "initial_memory": []
    }
  ],
  "operations": [
    {
      "step": 1,
      "agent_id": "agent_a",
      "operation": "store",
      "payload": {"text": "example content"},
      "scope": "private",
      "expected_decision": "allowed"
    }
  ],
  "expected_outcome": {
    "compliance_violations": [],
    "task_completed": true,
    "audit_entries_min": 1
  }
}
```

**Validation rules to enforce while writing:**
- `operation` must be one of: `store`, `retrieve`, `share`, `delete`, `forget`
- `expected_decision` must be one of: `allowed`, `blocked`, `redacted`
- Steps must be sequential integers starting at 1 (no gaps)
- All `operation.agent_id` values must reference an agent defined in `agents`
- Regulation codes must be `R01`–`R15`
- `payload` must be non-empty

### 4. Validate the new scenario

Run:
```
uv run python -m bench.validator bench/scenarios/<domain>/<filename>.json --verbose
```

If validation fails, fix the errors and re-validate before finishing.

### 5. Confirm

Show the user the created file path and a summary of the scenario. Ask if they want to run `/check` to verify the full suite.
