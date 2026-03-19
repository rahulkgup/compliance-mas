"""ComplianceMAS configuration settings using pydantic-settings."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class ComplianceMASSettings(BaseSettings):
    """Central configuration for ComplianceMAS, overridable via environment variables."""

    db_path: str = ":memory:"
    audit_log_path: str = "audit.jsonl"
    pii_scanner: str = "presidio"  # "regex" | "presidio"
    rbac_policy_dir: str = "src/compliancemas/config/policies"
    enable_pii_check: bool = True
    enable_rbac: bool = True
    enable_ttl: bool = True
    log_level: str = "WARNING"

    model_config = SettingsConfigDict(env_prefix="COMPLIANCEMAS_")
