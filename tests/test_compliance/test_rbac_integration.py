import json
import pytest
from pathlib import Path

from compliancemas.audit.logger import AuditLogger
from compliancemas.compliance.middleware import ComplianceMiddleware
from compliancemas.compliance.pii import PIIScanner
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.models import MemoryQuery, MemoryRecord, ShareRequest

class DummyBaseline:
    enable_rbac = True
    enable_pii_check = False
    enable_ttl = False
    enable_audit = True


@pytest.fixture
def rbac_env(tmp_path):
    policy_dir = tmp_path / "policies"
    policy_dir.mkdir()
    
    # Create dummy domain policy
    domain_content = """
domain: dummy
roles:
  doctor:
    can_read: [private, shared]
    can_write: [private, shared]
    can_share: [shared]
  intern:
    can_read: [private]
    can_share: []
  hr_spy:
    can_read: []
    can_share: []
"""
    (policy_dir / "dummy.yml").write_text(domain_content)
    
    audit_logger = AuditLogger(tmp_path / "audit.jsonl", tmp_path / "audit.db")
    memory_api = MemoryAPI(str(tmp_path / "test.db"), audit_logger)
    
    # Setup compliance
    middleware = ComplianceMiddleware(PIIScanner(), audit_logger, DummyBaseline(), policy_dir)
    middleware.register(memory_api)
    
    return memory_api


def test_rbac_role_allowed(rbac_env):
    """Test that an allowed role (doctor) can read and share."""
    rbac_env.store(
        MemoryRecord(record_id="test1", agent_id="doctor_1", payload={"patient": "Bob"}),
        scope="shared",
        access={"roles": ["doctor"]}
    )
    
    # Doctor retrieves
    q = MemoryQuery(agent_id="doctor_1", record_id="test1")
    records = rbac_env.retrieve(q, scope="shared", requester_role="doctor", requester_id="doctor_1")
    assert len(records) == 1
    
    # Doctor shares
    shared = rbac_env.share(
        ShareRequest(
            source_agent_id="doctor_1",
            target_agent_id="nurse_1",
            record_id=records[0].record_id
        )
    )
    assert shared is True


def test_rbac_role_denied(rbac_env):
    """Test that a restricted role (intern) is denied shared read/share."""
    rbac_env.store(
        MemoryRecord(record_id="test2", agent_id="system", payload={"diagnoses": "Flu"}),
        scope="shared",
        access={"roles": ["doctor", "intern"]}
    )
    
    # Intern tries to read shared memory
    q = MemoryQuery(agent_id="system", record_id="test2")
    with pytest.raises(PermissionError, match="Retrieve blocked by compliance hook"):
        rbac_env.retrieve(q, scope="shared", requester_role="intern", requester_id="intern_1")
    

def test_rbac_missing_role(rbac_env):
    """Test that a completely missing role fails closed."""
    rbac_env.store(
        MemoryRecord(record_id="test3", agent_id="system", payload={"secret": "key"}),
        scope="shared",
        access={"roles": ["alien"]}
    )
    
    q = MemoryQuery(agent_id="system", record_id="test3")
    with pytest.raises(PermissionError, match="Retrieve blocked by compliance hook"):
        rbac_env.retrieve(q, scope="shared", requester_role="alien", requester_id="unknown_agent")


def test_rbac_cross_domain_access(rbac_env):
    """Test cross-domain access fails if role shouldn't read it."""
    rbac_env.store(
        MemoryRecord(record_id="test4", agent_id="system", payload={"salary": 100}),
        scope="shared",
        access={"roles": ["hr_manager"]}
    )
    q = MemoryQuery(agent_id="system", record_id="test4")
    with pytest.raises(PermissionError, match="Retrieve blocked by compliance hook"):
        rbac_env.retrieve(q, scope="shared", requester_role="hr_spy", requester_id="hr_spy_1")
