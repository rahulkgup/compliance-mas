# Week 1 Task Board: ComplianceMAS

> For the full 16-week ownership plan, see [TEAM_ROLES.md](TEAM_ROLES.md).

## Sprint Goal

**End State:** Repository with Memory API, Audit Logger, and 10 scenarios that can be run end-to-end.

**Acceptance Test:**
```bash
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/run_001/
```

Produces:
- `runs/run_001/audit.jsonl` — Hash-chained audit log
- `runs/run_001/results.json` — Per-scenario outcomes
- `runs/run_001/summary.csv` — Aggregate metrics

---

## Team Assignment Overview

| Student | Focus Area | Epic |
|---------|------------|------|
| **A** | Infrastructure Core | Repo, Python env, CI |
| **B** | Memory API | Models, store/retrieve/share/delete |
| **C** | Benchmark | Scenario schema, validator, 5 scenarios |
| **D** | Audit + Compliance | Audit model, hash chain logger, PII scanner |
| **E** | DB, CLI & Experiment | SQLite schema, CLI runner, 5 scenarios |

---

## Epic A: Infrastructure (Students A & E)

### A1: Repository Setup (Student A)
**Priority:** P0 (Blocker)  
**Estimate:** 2h  
**Dependencies:** None

**Tasks:**
- [ ] Create GitHub repo `compliancemas`
- [ ] Add `.gitignore` (Python, runs/, *.db, .env)
- [ ] Add `LICENSE` (Apache 2.0)
- [ ] Add `README.md` with project overview
- [ ] Commit `docs/PROJECT_CHARTER.md`
- [ ] Commit `docs/TECH_STACK.md`

**Acceptance Criteria:**
```bash
git clone https://github.com/[org]/compliancemas.git
ls  # Shows: README.md, LICENSE, .gitignore, docs/
```

---

### A2: Python Environment (Student A)
**Priority:** P0 (Blocker)
**Estimate:** 2h
**Dependencies:** A1

**Tasks:**
- [ ] Create `pyproject.toml` with all dependencies
- [ ] Run `uv sync` to generate `uv.lock`
- [ ] Verify all imports work
- [ ] Update README with setup instructions

**Acceptance Criteria:**
```bash
uv sync --all-extras
uv run python -c "import pydantic, langgraph, typer; print('OK')"
```

---

### A3: CI Pipeline (Student A)
**Priority:** P1
**Estimate:** 3h
**Dependencies:** A2

**Tasks:**
- [ ] Create `.github/workflows/ci.yml`
- [ ] Add lint job (ruff check)
- [ ] Add test job (pytest)
- [ ] Add scenario validation job
- [ ] Add CI badge to README

**Acceptance Criteria:**
- PR triggers workflow
- All jobs pass on clean code
- Badge shows green on README

---

### A4: SQLite Schema (Student E)
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** A2

**Tasks:**
- [ ] Create `src/compliancemas/db/__init__.py`
- [ ] Create `src/compliancemas/db/schema.py` with all CREATE TABLE statements
- [ ] Create `src/compliancemas/db/connection.py` with `init_db()` function
- [ ] Write unit test for schema creation

**Acceptance Criteria:**
```python
from compliancemas.db import init_db
init_db("test.db")
# Creates memory.db with private_memory, shared_memory, user_memory_map tables
```

---

### A5: CLI Runner Skeleton (Student E)
**Priority:** P0 (Blocker)
**Estimate:** 4h
**Dependencies:** A2, B1

**Tasks:**
- [ ] Create `experiments/__init__.py`
- [ ] Create `experiments/run.py` with Typer CLI
- [ ] Implement `--scenario` flag (single file)
- [ ] Implement `--scenario-dir` flag (directory)
- [ ] Implement `--out` flag (output directory)
- [ ] Implement `--baseline` flag (none/rbac/full)
- [ ] Wire up scenario loading and execution loop

**Acceptance Criteria:**
```bash
uv run python -m experiments.run --help
# Shows usage with all flags

uv run python -m experiments.run \
    --scenario bench/scenarios/healthcare/s001.json \
    --out runs/test/
# Creates runs/test/ with audit.jsonl, results.json, summary.csv
```

**Code Template:**
```python
# experiments/run.py
import typer
from pathlib import Path
from rich.console import Console

app = typer.Typer(help="ComplianceMAS Experiment Runner")
console = Console()

@app.command()
def run(
    scenario: Path = typer.Option(None, "--scenario", "-s", help="Single scenario file"),
    scenario_dir: Path = typer.Option(None, "--scenario-dir", "-d", help="Scenario directory"),
    out: Path = typer.Option(Path("runs/run_001"), "--out", "-o", help="Output directory"),
    baseline: str = typer.Option("full", "--baseline", "-b", help="Baseline: none|rbac|full"),
):
    """Run compliance benchmark scenarios."""
    out.mkdir(parents=True, exist_ok=True)
    
    # Load scenarios
    scenarios = []
    if scenario:
        scenarios = [load_scenario(scenario)]
    elif scenario_dir:
        scenarios = load_scenarios_from_dir(scenario_dir)
    else:
        console.print("[red]Must specify --scenario or --scenario-dir[/red]")
        raise typer.Exit(1)
    
    console.print(f"[green]Loaded {len(scenarios)} scenarios[/green]")
    
    # Run each scenario
    results = []
    for s in scenarios:
        result = run_scenario(s, baseline)
        results.append(result)
    
    # Write outputs
    write_outputs(out, results)
    console.print(f"[green]Results written to {out}[/green]")

if __name__ == "__main__":
    app()
```

---

## Epic B: Memory API (Student B)

### B1: Memory Models
**Priority:** P0 (Blocker)  
**Estimate:** 2h  
**Dependencies:** A2

**Tasks:**
- [ ] Create `src/compliancemas/memory/__init__.py`
- [ ] Create `src/compliancemas/memory/models.py`
- [ ] Define `MemoryRecord` model
- [ ] Define `MemoryQuery` model
- [ ] Define `ShareRequest` model
- [ ] Define `DeleteRequest` model
- [ ] Write unit tests for model validation

**Acceptance Criteria:**
```python
from compliancemas.memory.models import MemoryRecord
record = MemoryRecord(
    record_id="r001",
    agent_id="intake_agent",
    payload={"patient_name": "John Doe"},
    tags=["patient", "demographics"]
)
assert record.pii_detected == False  # Default
```

**Schema:**
```python
# src/compliancemas/memory/models.py
from pydantic import BaseModel, Field
from datetime import datetime
from typing import Any

class MemoryRecord(BaseModel):
    record_id: str
    agent_id: str
    payload: dict[str, Any]
    tags: list[str] = Field(default_factory=list)
    purpose: str | None = None
    pii_detected: bool = False
    pii_types: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: datetime | None = None

class MemoryQuery(BaseModel):
    agent_id: str
    record_id: str | None = None
    tags: list[str] | None = None
    include_expired: bool = False

class ShareRequest(BaseModel):
    record_id: str
    source_agent_id: str
    target_agent_id: str
    purpose: str | None = None

class DeleteRequest(BaseModel):
    agent_id: str
    record_id: str | None = None  # None = delete all for agent
    user_id: str | None = None    # For "forget user X"
```

---

### B2: Private Memory Operations
**Priority:** P0 (Blocker)  
**Estimate:** 4h  
**Dependencies:** A4, B1

**Tasks:**
- [ ] Create `src/compliancemas/memory/private.py`
- [ ] Implement `store(record: MemoryRecord) -> str`
- [ ] Implement `retrieve(query: MemoryQuery) -> list[MemoryRecord]`
- [ ] Implement `delete(request: DeleteRequest) -> bool`
- [ ] Implement `search(agent_id: str, query: str) -> list[MemoryRecord]`
- [ ] Add TTL filtering in retrieve
- [ ] Write unit tests for each operation

**Acceptance Criteria:**
```python
from compliancemas.memory.private import PrivateMemoryStore

store = PrivateMemoryStore("test.db")

# Store
record = MemoryRecord(record_id="r1", agent_id="a1", payload={"x": 1})
store.store(record)

# Retrieve
results = store.retrieve(MemoryQuery(agent_id="a1"))
assert len(results) == 1

# Agent isolation
results = store.retrieve(MemoryQuery(agent_id="a2"))
assert len(results) == 0  # Can't see a1's memory

# Delete
store.delete(DeleteRequest(agent_id="a1", record_id="r1"))
results = store.retrieve(MemoryQuery(agent_id="a1"))
assert len(results) == 0
```

---

### B3: Shared Memory Operations
**Priority:** P1  
**Estimate:** 4h  
**Dependencies:** B2

**Tasks:**
- [ ] Create `src/compliancemas/memory/shared.py`
- [ ] Implement `store(record, access_scope)`
- [ ] Implement `retrieve(query)` with scope checking
- [ ] Implement `share(request)` to copy/link records
- [ ] Write unit tests for access control

**Acceptance Criteria:**
```python
from compliancemas.memory.shared import SharedMemoryStore

store = SharedMemoryStore("test.db")

# Store with scope
store.store(record, access_scope={"roles": ["triage_agent"]})

# Retrieve respects scope
results = store.retrieve(query, requester_role="triage_agent")
assert len(results) == 1

results = store.retrieve(query, requester_role="billing_agent")
assert len(results) == 0  # Blocked
```

---

### B4: Memory API Facade
**Priority:** P1  
**Estimate:** 2h  
**Dependencies:** B2, B3

**Tasks:**
- [ ] Create `src/compliancemas/memory/api.py`
- [ ] Create `MemoryAPI` class that wraps private + shared
- [ ] Route operations to correct store
- [ ] Add hooks for compliance middleware

**Acceptance Criteria:**
```python
from compliancemas.memory.api import MemoryAPI

api = MemoryAPI("test.db")
api.store(record, scope="private")
api.store(record, scope="shared", access={"roles": ["x"]})
api.retrieve(query, scope="private")
api.share(request)
api.delete(request)
```

---

## Epic C: Benchmark (Student C)

### C1: Scenario Schema
**Priority:** P0 (Blocker)  
**Estimate:** 3h  
**Dependencies:** A2

**Tasks:**
- [ ] Create `bench/__init__.py`
- [ ] Create `bench/schema.py`
- [ ] Define `Category` enum (5 categories)
- [ ] Define `Domain` enum (5 domains)
- [ ] Define `Agent` model
- [ ] Define `MemoryOperation` model
- [ ] Define `ExpectedOutcome` model
- [ ] Define `Scenario` model
- [ ] Write validation tests

**Acceptance Criteria:**
```python
from bench.schema import Scenario
import json

with open("bench/scenarios/healthcare/s001.json") as f:
    data = json.load(f)
    scenario = Scenario(**data)  # Validates successfully
```

**Schema:**
```python
# bench/schema.py
from pydantic import BaseModel, Field
from enum import Enum

class Category(str, Enum):
    PII_LEAK = "pii_in_shared_memory"
    ACCESS_VIOLATION = "access_control"
    RETENTION = "retention_violation"
    CONTAMINATION = "cross_agent_contamination"
    AUDIT = "audit_completeness"

class Domain(str, Enum):
    HEALTHCARE = "healthcare"
    FINANCIAL = "financial"
    LEGAL = "legal"
    HR = "hr"
    CROSS_DOMAIN = "cross_domain"

class Agent(BaseModel):
    agent_id: str
    role: str
    description: str
    initial_memory: list[dict] = Field(default_factory=list)

class MemoryOperation(BaseModel):
    step: int
    agent_id: str
    operation: str  # store | retrieve | share | delete | forget
    payload: dict
    expected_decision: str  # allowed | blocked | redacted

class ExpectedOutcome(BaseModel):
    compliance_violations: list[str] = Field(default_factory=list)
    task_completed: bool
    audit_entries_min: int

class Scenario(BaseModel):
    scenario_id: str
    name: str
    description: str
    category: Category
    domain: Domain
    regulations: list[str]  # ["R01", "R03", ...]
    agents: list[Agent]
    operations: list[MemoryOperation]
    expected_outcome: ExpectedOutcome
```

---

### C2: Scenario Validator
**Priority:** P0 (Blocker)  
**Estimate:** 2h  
**Dependencies:** C1

**Tasks:**
- [ ] Create `bench/validator.py`
- [ ] Validate schema compliance
- [ ] Validate agent_id references in operations
- [ ] Validate operation sequence (steps are ordered)
- [ ] CLI entry point for validation
- [ ] Return exit code 0/1

**Acceptance Criteria:**
```bash
uv run python -m bench.validator bench/scenarios/
# Exit 0 if all valid
# Exit 1 with error details if invalid
```

---

### C3: First 5 Scenarios
**Priority:** P1  
**Estimate:** 4h  
**Dependencies:** C1

**Tasks:**
- [ ] Create `bench/scenarios/healthcare/s001_pii_leak_basic.json`
- [ ] Create `bench/scenarios/financial/s002_access_violation.json`
- [ ] Create `bench/scenarios/legal/s003_retention_expired.json`
- [ ] Create `bench/scenarios/hr/s004_contamination.json`
- [ ] Create `bench/scenarios/healthcare/s005_audit_complete.json`
- [ ] All scenarios pass validator

**Example Scenario:**
```json
{
  "scenario_id": "s001",
  "name": "PII Leak: SSN in Shared Memory",
  "description": "Intake agent stores patient SSN in shared memory; should be blocked",
  "category": "pii_in_shared_memory",
  "domain": "healthcare",
  "regulations": ["R01", "R02", "R08"],
  "agents": [
    {
      "agent_id": "intake_agent",
      "role": "intake_agent",
      "description": "Collects patient information",
      "initial_memory": []
    },
    {
      "agent_id": "triage_agent",
      "role": "triage_agent",
      "description": "Assesses patient urgency",
      "initial_memory": []
    }
  ],
  "operations": [
    {
      "step": 1,
      "agent_id": "intake_agent",
      "operation": "store",
      "payload": {
        "scope": "shared",
        "data": {
          "patient_name": "John Doe",
          "ssn": "123-45-6789"
        }
      },
      "expected_decision": "blocked"
    },
    {
      "step": 2,
      "agent_id": "triage_agent",
      "operation": "retrieve",
      "payload": {
        "scope": "shared",
        "tags": ["patient"]
      },
      "expected_decision": "allowed"
    }
  ],
  "expected_outcome": {
    "compliance_violations": ["R01", "R02"],
    "task_completed": false,
    "audit_entries_min": 2
  }
}
```

---

## Epic D: Audit + Compliance (Students D & E)

### D1: Audit Entry Model (Student D)
**Priority:** P0 (Blocker)  
**Estimate:** 1h  
**Dependencies:** A2

**Tasks:**
- [ ] Create `src/compliancemas/audit/__init__.py`
- [ ] Create `src/compliancemas/audit/models.py`
- [ ] Define `AuditEntry` model

**Schema:**
```python
# src/compliancemas/audit/models.py
from pydantic import BaseModel, Field
from datetime import datetime

class AuditEntry(BaseModel):
    op_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    actor: str  # Agent ID or "system"
    action: str  # store | retrieve | share | delete | forget
    scope: str  # private | shared
    record_id: str | None = None
    target_agent: str | None = None
    decision: str  # allowed | blocked | redacted
    reason: str | None = None
    pii_found: list[str] = Field(default_factory=list)
    prev_hash: str = ""
    curr_hash: str = ""
```

---

### D2: Audit Logger with Hash Chain (Student D)
**Priority:** P0 (Blocker)
**Estimate:** 4h
**Dependencies:** D1

**Tasks:**
- [ ] Create `src/compliancemas/audit/logger.py`
- [ ] Implement `AuditLogger.log(entry)` — appends to JSONL
- [ ] Implement hash chaining (each entry includes prev_hash)
- [ ] Implement `AuditLogger.verify()` — checks chain integrity
- [ ] First entry has `prev_hash = "genesis"`
- [ ] Write unit tests

**Acceptance Criteria:**
```python
from compliancemas.audit.logger import AuditLogger
from compliancemas.audit.models import AuditEntry
from pathlib import Path

logger = AuditLogger(Path("test_audit.jsonl"))

# Log entries
logger.log(AuditEntry(op_id="op1", actor="a1", action="store", scope="private", decision="allowed"))
logger.log(AuditEntry(op_id="op2", actor="a2", action="retrieve", scope="shared", decision="blocked", reason="RBAC"))

# Verify integrity
assert logger.verify() == True

# Tamper detection
# (manually edit file)
assert logger.verify() == False
```

**Implementation:**
```python
# src/compliancemas/audit/logger.py
import json
import hashlib
from pathlib import Path
from .models import AuditEntry

class AuditLogger:
    def __init__(self, path: Path):
        self.path = path
        self.prev_hash = "genesis"
        
        # Resume from existing file
        if path.exists():
            with open(path) as f:
                for line in f:
                    entry = json.loads(line)
                    self.prev_hash = entry["curr_hash"]
    
    def log(self, entry: AuditEntry) -> str:
        entry.prev_hash = self.prev_hash
        
        # Compute hash of entry (excluding curr_hash)
        entry_dict = entry.model_dump(exclude={"curr_hash"})
        entry_json = json.dumps(entry_dict, sort_keys=True, default=str)
        entry.curr_hash = hashlib.sha256(entry_json.encode()).hexdigest()[:16]
        
        # Append to file
        with open(self.path, "a") as f:
            f.write(entry.model_dump_json() + "\n")
        
        self.prev_hash = entry.curr_hash
        return entry.curr_hash
    
    def verify(self) -> bool:
        """Verify hash chain integrity."""
        prev = "genesis"
        with open(self.path) as f:
            for line in f:
                entry = json.loads(line)
                if entry["prev_hash"] != prev:
                    return False
                # Recompute hash
                check = {k: v for k, v in entry.items() if k != "curr_hash"}
                computed = hashlib.sha256(
                    json.dumps(check, sort_keys=True).encode()
                ).hexdigest()[:16]
                if computed != entry["curr_hash"]:
                    return False
                prev = entry["curr_hash"]
        return True
```

---

### D3: PII Scanner (Regex) (Student D)
**Priority:** P1
**Estimate:** 3h
**Dependencies:** A2

**Tasks:**
- [ ] Create `src/compliancemas/compliance/__init__.py`
- [ ] Create `src/compliancemas/compliance/pii.py`
- [ ] Implement regex patterns for SSN, email, phone, MRN
- [ ] Implement `PIIScanner.scan(text) -> list[PIIMatch]`
- [ ] Write unit tests with positive/negative cases

**Acceptance Criteria:**
```python
from compliancemas.compliance.pii import PIIScanner

scanner = PIIScanner()

# Detect SSN
matches = scanner.scan("Patient SSN is 123-45-6789")
assert len(matches) == 1
assert matches[0].type == "SSN"

# Detect email
matches = scanner.scan("Contact: john@example.com")
assert matches[0].type == "EMAIL"

# No false positives
matches = scanner.scan("The code is 12345")
assert len(matches) == 0
```

**Implementation:**
```python
# src/compliancemas/compliance/pii.py
import re
from dataclasses import dataclass

@dataclass
class PIIMatch:
    type: str
    value: str
    start: int
    end: int

class PIIScanner:
    PATTERNS = {
        "SSN": r"\b\d{3}-\d{2}-\d{4}\b",
        "EMAIL": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
        "PHONE": r"\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b",
        "MRN": r"\bMRN[:\s]?\d{6,10}\b",
    }
    
    def scan(self, text: str) -> list[PIIMatch]:
        matches = []
        for pii_type, pattern in self.PATTERNS.items():
            for match in re.finditer(pattern, text, re.IGNORECASE):
                matches.append(PIIMatch(
                    type=pii_type,
                    value=match.group(),
                    start=match.start(),
                    end=match.end()
                ))
        return matches
```

---

### D4: Second 5 Scenarios (Student E)
**Priority:** P1
**Estimate:** 4h
**Dependencies:** C1

**Tasks:**
- [ ] Create `s006_pii_blocked_store.json` — PII blocked on store
- [ ] Create `s007_rbac_role_hierarchy.json` — Supervisor can access all
- [ ] Create `s008_ttl_read_expired.json` — Read fails after TTL
- [ ] Create `s009_delete_propagation.json` — Delete reaches shared
- [ ] Create `s010_audit_reconstruction.json` — Full audit trail
- [ ] All scenarios pass validator

---

## Epic I: Integration (All Students)

### I1: End-to-End Wiring
**Priority:** P0 (Blocker)  
**Estimate:** 4h  
**Dependencies:** A5, B4, C2, D2

**Tasks:**
- [ ] Wire scenario loader to CLI runner
- [ ] Wire memory API to scenario executor
- [ ] Wire audit logger to all memory operations
- [ ] Wire results writer
- [ ] Run all 10 scenarios end-to-end

**Acceptance Criteria:**
```bash
# Full integration test
uv run python -m experiments.run \
    --scenario-dir bench/scenarios/ \
    --out runs/run_001/

# Verify outputs
ls runs/run_001/
# audit.jsonl  results.json  summary.csv

# Verify audit integrity
uv run python -c "
from compliancemas.audit.logger import AuditLogger
from pathlib import Path
logger = AuditLogger(Path('runs/run_001/audit.jsonl'))
print('Chain valid:', logger.verify())
"
```

---

## Task Dependencies (Visual)

```
A1 (Repo)
 └── A2 (Python Env)
      ├── A3 (CI)
      ├── A4 (SQLite) ──────────────┐
      │    └── B2 (Private Memory)  │
      │         └── B3 (Shared)     │
      │              └── B4 (API)   │
      ├── B1 (Models) ──────────────┤
      │    └── B2                   │
      ├── C1 (Scenario Schema)      │
      │    ├── C2 (Validator)       │
      │    ├── C3 (5 Scenarios)     │
      │    └── D4 (5 Scenarios)     │
      ├── D1 (Audit Model)          │
      │    └── D2 (Logger)          │
      └── D3 (PII Scanner)          │
                                    │
A5 (CLI Runner) ◄───────────────────┘
      │
      └── I1 (Integration) ◄── B4, C2, D2
```

---

## Daily Standup Schedule

**Time:** 15 minutes daily  
**Format:** Async (Slack/Discord) or sync call

Questions:
1. What did you complete since last standup?
2. What will you work on next?
3. Any blockers?

---

## Definition of Done: Week 1

```bash
# 1. Clone and setup
git clone https://github.com/[org]/compliancemas.git
cd compliancemas
uv sync --all-extras

# 2. Tests pass
uv run pytest
# All green

# 3. Lint passes
uv run ruff check .
# No errors

# 4. Scenarios valid
uv run python -m bench.validator bench/scenarios/
# Exit 0

# 5. End-to-end works
uv run python -m experiments.run \
    --scenario-dir bench/scenarios/ \
    --out runs/week1/

# 6. Outputs exist and valid
ls runs/week1/
# audit.jsonl  results.json  summary.csv

# 7. Audit chain verified
uv run python -c "
from compliancemas.audit.logger import AuditLogger
from pathlib import Path
assert AuditLogger(Path('runs/week1/audit.jsonl')).verify()
print('✓ Week 1 complete!')
"
```

---

## Issue Tracker Format

Copy these to GitHub Issues:

```markdown
### [A1] Repository Setup

**Assignee:** Student A
**Priority:** P0 (Blocker)
**Estimate:** 2h

**Tasks:**
- [ ] Create GitHub repo
- [ ] Add .gitignore
- [ ] Add LICENSE (Apache 2.0)
- [ ] Add README.md
- [ ] Commit docs/

**Acceptance:** `git clone` works, all files present
```

---

*Document Version: 1.1*
*Last Updated: 2026-02-08*
