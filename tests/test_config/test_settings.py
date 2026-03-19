"""Unit tests for ComplianceMASSettings."""

from compliancemas.config.settings import ComplianceMASSettings


def test_default_values():
    """Test that default values are correct."""
    s = ComplianceMASSettings()
    assert s.db_path == ":memory:"
    assert s.audit_log_path == "audit.jsonl"
    assert s.pii_scanner == "presidio"
    assert s.rbac_policy_dir == "src/compliancemas/config/policies"
    assert s.enable_pii_check is True
    assert s.enable_rbac is True
    assert s.enable_ttl is True
    assert s.log_level == "WARNING"


def test_env_var_override(monkeypatch):
    """Test that env vars override defaults."""
    monkeypatch.setenv("COMPLIANCEMAS_PII_SCANNER", "regex")
    monkeypatch.setenv("COMPLIANCEMAS_LOG_LEVEL", "DEBUG")
    s = ComplianceMASSettings()
    assert s.pii_scanner == "regex"
    assert s.log_level == "DEBUG"


def test_env_var_bool_override(monkeypatch):
    """Test that boolean env vars override defaults."""
    monkeypatch.setenv("COMPLIANCEMAS_ENABLE_PII_CHECK", "false")
    s = ComplianceMASSettings()
    assert s.enable_pii_check is False


def test_db_path_override(monkeypatch):
    """Test db_path can be overridden via env var."""
    monkeypatch.setenv("COMPLIANCEMAS_DB_PATH", "/tmp/test.db")
    s = ComplianceMASSettings()
    assert s.db_path == "/tmp/test.db"
