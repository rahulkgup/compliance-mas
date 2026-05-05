#!/usr/bin/env bash
# setup_github_project.sh
#
# Creates the GitHub Project board (Kanban) and Week 1 issues.
#
# Prerequisites:
#   gh auth login
#
# Usage:
#   ./scripts/setup_github_project.sh [OWNER/REPO]
#
# Example:
#   ./scripts/setup_github_project.sh rahulkgup/compliance-mas

set -euo pipefail

REPO="${1:-$(gh repo view --json nameWithOwner -q .nameWithOwner)}"
echo "==> Target repo: $REPO"

# ── 1. Labels ────────────────────────────────────────────────────────────────

echo ""
echo "==> Creating labels..."

declare -A LABELS=(
  ["P0-blocker"]="B60205|Priority 0 - Blocker"
  ["P1"]="D93F0B|Priority 1"
  ["epic:infrastructure"]="0E8A16|Epic A: Infrastructure"
  ["epic:memory-api"]="1D76DB|Epic B: Memory API"
  ["epic:benchmark"]="5319E7|Epic C: Benchmark"
  ["epic:audit"]="FBCA04|Epic D: Audit + Compliance"
  ["epic:integration"]="F9D0C4|Epic I: Integration"
  ["student-A"]="C2E0C6|Assigned to Student A"
  ["student-B"]="BFD4F2|Assigned to Student B"
  ["student-C"]="D4C5F9|Assigned to Student C"
  ["student-D"]="FEF2C0|Assigned to Student D"
  ["student-E"]="F9D0C4|Assigned to Student E"
  ["all-students"]="E6E6E6|All students"
  ["week-1"]="006B75|Week 1 Sprint"
)

for name in "${!LABELS[@]}"; do
  IFS='|' read -r color desc <<< "${LABELS[$name]}"
  gh label create "$name" --color "$color" --description "$desc" --repo "$REPO" --force 2>/dev/null \
    && echo "  + $name" \
    || echo "  ~ $name (exists)"
done

# ── 2. Milestone ─────────────────────────────────────────────────────────────

echo ""
echo "==> Creating milestone..."

gh api "repos/$REPO/milestones" \
  -f title="Week 1: Foundation" \
  -f description="Repository with Memory API, Audit Logger, and 10 scenarios that can be run end-to-end." \
  -f state="open" 2>/dev/null \
  && echo "  + Week 1: Foundation" \
  || echo "  ~ Week 1: Foundation (may exist)"

# ── 3. Issues ─────────────────────────────────────────────────────────────────

echo ""
echo "==> Creating issues..."

create_issue() {
  local title="$1"
  local labels="$2"
  local body="$3"

  # Check if issue already exists
  existing=$(gh issue list --repo "$REPO" --search "in:title $title" --json number -q '.[0].number' 2>/dev/null || true)
  if [[ -n "$existing" ]]; then
    echo "  ~ $title (#$existing exists)"
    return
  fi

  url=$(gh issue create --repo "$REPO" \
    --title "$title" \
    --label "$labels" \
    --milestone "Week 1: Foundation" \
    --body "$body")
  echo "  + $title -> $url"
}

# ── A1 ──
create_issue "[A1] Repository Setup" \
  "P0-blocker,epic:infrastructure,student-A,week-1" \
  "## Repository Setup

**Assignee:** Student A
**Priority:** P0 (Blocker) | **Estimate:** 2h
**Dependencies:** None

### Tasks
- [ ] Create GitHub repo \`compliancemas\`
- [ ] Add \`.gitignore\` (Python, runs/, *.db, .env)
- [ ] Add \`LICENSE\` (Apache 2.0)
- [ ] Add \`README.md\` with project overview
- [ ] Commit \`docs/PROJECT_CHARTER.md\`
- [ ] Commit \`docs/TECH_STACK.md\`

### Acceptance Criteria
\`\`\`bash
git clone https://github.com/[org]/compliancemas.git
ls  # Shows: README.md, LICENSE, .gitignore, docs/
\`\`\`"

# ── A2 ──
create_issue "[A2] Python Environment" \
  "P0-blocker,epic:infrastructure,student-A,week-1" \
  "## Python Environment

**Assignee:** Student A
**Priority:** P0 (Blocker) | **Estimate:** 2h
**Dependencies:** A1

### Tasks
- [ ] Create \`pyproject.toml\` with all dependencies
- [ ] Run \`uv sync\` to generate \`uv.lock\`
- [ ] Verify all imports work
- [ ] Update README with setup instructions

### Acceptance Criteria
\`\`\`bash
uv sync --all-extras
uv run python -c \"import pydantic, langgraph, typer; print('OK')\"
\`\`\`"

# ── A3 ──
create_issue "[A3] CI Pipeline" \
  "P1,epic:infrastructure,student-A,week-1" \
  "## CI Pipeline

**Assignee:** Student A
**Priority:** P1 | **Estimate:** 3h
**Dependencies:** A2

### Tasks
- [ ] Create \`.github/workflows/ci.yml\`
- [ ] Add lint job (ruff check)
- [ ] Add test job (pytest)
- [ ] Add scenario validation job
- [ ] Add CI badge to README

### Acceptance Criteria
- PR triggers workflow
- All jobs pass on clean code
- Badge shows green on README"

# ── A4 ──
create_issue "[A4] SQLite Schema" \
  "P0-blocker,epic:infrastructure,student-E,week-1" \
  "## SQLite Schema

**Assignee:** Student E
**Priority:** P0 (Blocker) | **Estimate:** 3h
**Dependencies:** A2

### Tasks
- [ ] Create \`src/compliancemas/db/__init__.py\`
- [ ] Create \`src/compliancemas/db/schema.py\` with all CREATE TABLE statements
- [ ] Create \`src/compliancemas/db/connection.py\` with \`init_db()\` function
- [ ] Write unit test for schema creation

### Acceptance Criteria
\`\`\`python
from compliancemas.db import init_db
init_db(\"test.db\")
# Creates memory.db with private_memory, shared_memory, user_memory_map tables
\`\`\`"

# ── A5 ──
create_issue "[A5] CLI Runner Skeleton" \
  "P0-blocker,epic:infrastructure,student-E,week-1" \
  "## CLI Runner Skeleton

**Assignee:** Student E
**Priority:** P0 (Blocker) | **Estimate:** 4h
**Dependencies:** A2, B1

### Tasks
- [ ] Create \`experiments/__init__.py\`
- [ ] Create \`experiments/run.py\` with Typer CLI
- [ ] Implement \`--scenario\` flag (single file)
- [ ] Implement \`--scenario-dir\` flag (directory)
- [ ] Implement \`--out\` flag (output directory)
- [ ] Implement \`--baseline\` flag (none/rbac/full)
- [ ] Wire up scenario loading and execution loop

### Acceptance Criteria
\`\`\`bash
uv run python -m experiments.run --help
uv run python -m experiments.run \\
    --scenario bench/scenarios/healthcare/s001.json \\
    --out runs/test/
\`\`\`"

# ── B1 ──
create_issue "[B1] Memory Models" \
  "P0-blocker,epic:memory-api,student-B,week-1" \
  "## Memory Models

**Assignee:** Student B
**Priority:** P0 (Blocker) | **Estimate:** 2h
**Dependencies:** A2

### Tasks
- [ ] Create \`src/compliancemas/memory/__init__.py\`
- [ ] Create \`src/compliancemas/memory/models.py\`
- [ ] Define \`MemoryRecord\` model
- [ ] Define \`MemoryQuery\` model
- [ ] Define \`ShareRequest\` model
- [ ] Define \`DeleteRequest\` model
- [ ] Write unit tests for model validation

### Acceptance Criteria
\`\`\`python
from compliancemas.memory.models import MemoryRecord
record = MemoryRecord(
    record_id=\"r001\", agent_id=\"intake_agent\",
    payload={\"patient_name\": \"John Doe\"},
    tags=[\"patient\", \"demographics\"]
)
assert record.pii_detected == False
\`\`\`"

# ── B2 ──
create_issue "[B2] Private Memory Operations" \
  "P0-blocker,epic:memory-api,student-B,week-1" \
  "## Private Memory Operations

**Assignee:** Student B
**Priority:** P0 (Blocker) | **Estimate:** 4h
**Dependencies:** A4, B1

### Tasks
- [ ] Create \`src/compliancemas/memory/private.py\`
- [ ] Implement \`store(record) -> str\`
- [ ] Implement \`retrieve(query) -> list[MemoryRecord]\`
- [ ] Implement \`delete(request) -> bool\`
- [ ] Implement \`search(agent_id, query) -> list[MemoryRecord]\`
- [ ] Add TTL filtering in retrieve
- [ ] Write unit tests for each operation

### Acceptance Criteria
- Store/retrieve works per agent
- Agent isolation enforced (agent a2 cannot see a1's memory)
- Delete removes records
- TTL filtering excludes expired records"

# ── B3 ──
create_issue "[B3] Shared Memory Operations" \
  "P1,epic:memory-api,student-B,week-1" \
  "## Shared Memory Operations

**Assignee:** Student B
**Priority:** P1 | **Estimate:** 4h
**Dependencies:** B2

### Tasks
- [ ] Create \`src/compliancemas/memory/shared.py\`
- [ ] Implement \`store(record, access_scope)\`
- [ ] Implement \`retrieve(query)\` with scope checking
- [ ] Implement \`share(request)\` to copy/link records
- [ ] Write unit tests for access control

### Acceptance Criteria
- Store with access_scope works
- Retrieve respects role-based scope
- Unauthorized roles are blocked"

# ── B4 ──
create_issue "[B4] Memory API Facade" \
  "P1,epic:memory-api,student-B,week-1" \
  "## Memory API Facade

**Assignee:** Student B
**Priority:** P1 | **Estimate:** 2h
**Dependencies:** B2, B3

### Tasks
- [ ] Create \`src/compliancemas/memory/api.py\`
- [ ] Create \`MemoryAPI\` class wrapping private + shared stores
- [ ] Route operations to correct store
- [ ] Add hooks for compliance middleware

### Acceptance Criteria
\`\`\`python
from compliancemas.memory.api import MemoryAPI
api = MemoryAPI(\"test.db\")
api.store(record, scope=\"private\")
api.store(record, scope=\"shared\", access={\"roles\": [\"x\"]})
api.retrieve(query, scope=\"private\")
api.share(request)
api.delete(request)
\`\`\`"

# ── C1 ──
create_issue "[C1] Scenario Schema" \
  "P0-blocker,epic:benchmark,student-C,week-1" \
  "## Scenario Schema

**Assignee:** Student C
**Priority:** P0 (Blocker) | **Estimate:** 3h
**Dependencies:** A2

### Tasks
- [ ] Create \`bench/__init__.py\`
- [ ] Create \`bench/schema.py\`
- [ ] Define \`Category\` enum (5 categories)
- [ ] Define \`Domain\` enum (5 domains)
- [ ] Define \`Agent\` model
- [ ] Define \`MemoryOperation\` model
- [ ] Define \`ExpectedOutcome\` model
- [ ] Define \`Scenario\` model
- [ ] Write validation tests

### Acceptance Criteria
\`\`\`python
from bench.schema import Scenario
import json
with open(\"bench/scenarios/healthcare/s001.json\") as f:
    scenario = Scenario(**json.load(f))  # Validates
\`\`\`"

# ── C2 ──
create_issue "[C2] Scenario Validator" \
  "P0-blocker,epic:benchmark,student-C,week-1" \
  "## Scenario Validator

**Assignee:** Student C
**Priority:** P0 (Blocker) | **Estimate:** 2h
**Dependencies:** C1

### Tasks
- [ ] Create \`bench/validator.py\`
- [ ] Validate schema compliance
- [ ] Validate agent_id references in operations
- [ ] Validate operation sequence (steps are ordered)
- [ ] CLI entry point for validation
- [ ] Return exit code 0/1

### Acceptance Criteria
\`\`\`bash
uv run python -m bench.validator bench/scenarios/
# Exit 0 if all valid, exit 1 with details if invalid
\`\`\`"

# ── C3 ──
create_issue "[C3] First 5 Scenarios" \
  "P1,epic:benchmark,student-C,week-1" \
  "## First 5 Scenarios

**Assignee:** Student C
**Priority:** P1 | **Estimate:** 4h
**Dependencies:** C1

### Tasks
- [ ] Create \`bench/scenarios/healthcare/s001_pii_leak_basic.json\`
- [ ] Create \`bench/scenarios/financial/s002_access_violation.json\`
- [ ] Create \`bench/scenarios/legal/s003_retention_expired.json\`
- [ ] Create \`bench/scenarios/hr/s004_contamination.json\`
- [ ] Create \`bench/scenarios/healthcare/s005_audit_complete.json\`
- [ ] All scenarios pass validator"

# ── D1 ──
create_issue "[D1] Audit Entry Model" \
  "P0-blocker,epic:audit,student-D,week-1" \
  "## Audit Entry Model

**Assignee:** Student D
**Priority:** P0 (Blocker) | **Estimate:** 1h
**Dependencies:** A2

### Tasks
- [ ] Create \`src/compliancemas/audit/__init__.py\`
- [ ] Create \`src/compliancemas/audit/models.py\`
- [ ] Define \`AuditEntry\` model with hash chain fields (op_id, timestamp, actor, action, scope, record_id, target_agent, decision, reason, pii_found, prev_hash, curr_hash)"

# ── D2 ──
create_issue "[D2] Audit Logger with Hash Chain" \
  "P0-blocker,epic:audit,student-D,week-1" \
  "## Audit Logger with Hash Chain

**Assignee:** Student D
**Priority:** P0 (Blocker) | **Estimate:** 4h
**Dependencies:** D1

### Tasks
- [ ] Create \`src/compliancemas/audit/logger.py\`
- [ ] Implement \`AuditLogger.log(entry)\` — appends to JSONL
- [ ] Implement hash chaining (each entry includes prev_hash)
- [ ] Implement \`AuditLogger.verify()\` — checks chain integrity
- [ ] First entry has \`prev_hash = \"genesis\"\`
- [ ] Write unit tests

### Acceptance Criteria
- Log entries append to JSONL with SHA256 hash chaining
- \`verify()\` returns True on valid chain
- \`verify()\` returns False after tampering"

# ── D3 ──
create_issue "[D3] PII Scanner (Regex)" \
  "P1,epic:audit,student-D,week-1" \
  "## PII Scanner (Regex)

**Assignee:** Student D
**Priority:** P1 | **Estimate:** 3h
**Dependencies:** A2

### Tasks
- [ ] Create \`src/compliancemas/compliance/__init__.py\`
- [ ] Create \`src/compliancemas/compliance/pii.py\`
- [ ] Implement regex patterns for SSN, email, phone, MRN
- [ ] Implement \`PIIScanner.scan(text) -> list[PIIMatch]\`
- [ ] Write unit tests with positive/negative cases

### Acceptance Criteria
- Detects SSN, email, phone, MRN patterns
- No false positives on plain numbers"

# ── D4 ──
create_issue "[D4] Second 5 Scenarios" \
  "P1,epic:audit,student-E,week-1" \
  "## Second 5 Scenarios

**Assignee:** Student E
**Priority:** P1 | **Estimate:** 4h
**Dependencies:** C1

### Tasks
- [ ] Create \`s006_pii_blocked_store.json\` — PII blocked on store
- [ ] Create \`s007_rbac_role_hierarchy.json\` — Supervisor can access all
- [ ] Create \`s008_ttl_read_expired.json\` — Read fails after TTL
- [ ] Create \`s009_delete_propagation.json\` — Delete reaches shared
- [ ] Create \`s010_audit_reconstruction.json\` — Full audit trail
- [ ] All scenarios pass validator"

# ── I1 ──
create_issue "[I1] End-to-End Wiring" \
  "P0-blocker,epic:integration,all-students,week-1" \
  "## End-to-End Wiring

**Assignee:** All students
**Priority:** P0 (Blocker) | **Estimate:** 4h
**Dependencies:** A5, B4, C2, D2

### Tasks
- [ ] Wire scenario loader to CLI runner
- [ ] Wire memory API to scenario executor
- [ ] Wire audit logger to all memory operations
- [ ] Wire results writer
- [ ] Run all 10 scenarios end-to-end

### Acceptance Criteria
\`\`\`bash
uv run python -m experiments.run \\
    --scenario-dir bench/scenarios/ --out runs/run_001/
ls runs/run_001/   # audit.jsonl results.json summary.csv
\`\`\`"

# ── 4. Project Board ─────────────────────────────────────────────────────────

echo ""
echo "==> Creating GitHub Project board..."

# Get the owner (user or org)
OWNER="${REPO%%/*}"

# Create project
PROJECT_URL=$(gh project create \
  --owner "$OWNER" \
  --title "ComplianceMAS - Week 1 Sprint" \
  --format json 2>/dev/null | jq -r '.url' 2>/dev/null || true)

if [[ -z "$PROJECT_URL" || "$PROJECT_URL" == "null" ]]; then
  echo "  ! Could not create project (may need --owner flag or PAT with project scope)"
  echo "  ! Manual step: Create project at https://github.com/orgs/$OWNER/projects/new"
  echo ""
  echo "==> To set up columns manually:"
  echo "    1. Go to https://github.com/users/$OWNER/projects"
  echo "    2. Create 'ComplianceMAS - Week 1 Sprint' (Board view)"
  echo "    3. Add columns: To Do | In Progress | Review | Done"
  echo "    4. Add all week-1 issues to the project"
else
  echo "  + Project created: $PROJECT_URL"
  PROJECT_NUM=$(echo "$PROJECT_URL" | grep -oP '\d+$')

  # Create status field columns (To Do, In Progress, Review, Done)
  echo "  Setting up Kanban columns..."

  # Add all week-1 issues to the project
  echo "  Adding issues to project..."
  gh issue list --repo "$REPO" --label "week-1" --json number -q '.[].number' | while read -r num; do
    gh project item-add "$PROJECT_NUM" --owner "$OWNER" --url "https://github.com/$REPO/issues/$num" 2>/dev/null \
      && echo "    + Issue #$num added" \
      || echo "    ~ Issue #$num (may already exist)"
  done
fi

# ── Summary ───────────────────────────────────────────────────────────────────

echo ""
echo "============================================"
echo "  Setup complete!"
echo "============================================"
echo ""
echo "Issues created:"
echo "  Epic A (Infrastructure): A1-A3  [Student A], A4-A5 [Student E]"
echo "  Epic B (Memory API):     B1-B4  [Student B]"
echo "  Epic C (Benchmark):      C1-C3  [Student C]"
echo "  Epic D (Audit):          D1-D3  [Student D], D4 [Student E]"
echo "  Epic I (Integration):    I1     [All]"
echo ""
echo "Kanban columns: To Do | In Progress | Review | Done"
echo ""
echo "View issues: https://github.com/$REPO/issues?q=label%3Aweek-1"
