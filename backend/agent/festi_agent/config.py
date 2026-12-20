from __future__ import annotations

import os
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration, read from the environment or a local .env file."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="AGENT_", extra="ignore")

    # Provider: auto | openai | bedrock | heuristic
    provider: str = "auto"

    # OpenAI-compatible endpoint (works with OpenAI, Azure OpenAI gateways, Groq, Ollama, vLLM)
    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    openai_vision_model: str = "gpt-4o-mini"
    openai_transcribe_model: str = "whisper-1"

    # AWS shared / integrations
    aws_region: str = "ap-south-1"

    # Amazon Bedrock
    bedrock_model_id: str = "amazon.nova-pro-v1:0"
    bedrock_region: str = "us-east-1"
    bedrock_enabled: bool = False

    # Amazon Bedrock AgentCore (optional; fail-open)
    agentcore_enabled: bool = False
    agentcore_region: str = "us-east-1"
    agentcore_memory_id: str | None = None
    agentcore_runtime_arn: str | None = None
    agentcore_gateway_url: str | None = None

    # AWS Lambda operations worker, Amazon SES and observability
    ops_lambda_name: str | None = None
    ops_lambda_region: str | None = None
    ses_sender: str | None = None
    ses_region: str | None = None
    log_level: str = "INFO"

    # Persistence: auto | json | dynamodb | rds | memory
    store_backend: str = "auto"
    dynamodb_table: str | None = None
    dynamodb_region: str | None = None
    dynamodb_state_key: str = "STATE"
    rds_cluster_arn: str | None = None
    rds_secret_arn: str | None = None
    rds_database: str = "festsync"
    rds_region: str | None = None

    # Amazon S3 artifacts (optional; exports, uploads, reports)
    s3_bucket: str | None = None
    s3_region: str | None = None
    s3_prefix: str = "agent"
    s3_presign_seconds: int = 3600

    # Amazon Cognito (optional JWT authentication)
    cognito_region: str | None = None
    cognito_user_pool_id: str | None = None
    cognito_app_client_id: str | None = None
    cognito_required: bool = True
    local_demo: bool = False

    # Amazon SageMaker AI optional inference endpoint
    sagemaker_endpoint_name: str | None = None
    sagemaker_region: str | None = None

    # Behaviour
    timezone: str = "Asia/Kolkata"
    locale: str = "en-IN"
    currency: str = "INR"
    max_tool_steps: int = 8
    history_limit: int = 40
    max_upload_mb: int = 15
    session_ttl_hours: int = 72

    # Storage: JSON file by default; set AGENT_STORE_PATH="" for in-memory
    store_path: str = "data/agent_store.json"

    # HTTP
    cors_origins: str = "*"

    # Optional routing / maps provider. Without it travel times are estimates.
    osrm_base_url: str | None = None

    @property
    def cors_origin_list(self) -> list[str]:
        if not self.cors_origins or self.cors_origins.strip() == "*":
            return ["*"]
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def cognito_enabled(self) -> bool:
        return bool(self.cognito_user_pool_id and self.cognito_app_client_id)

    @property
    def resolved_store_backend(self) -> str:
        choice = (self.store_backend or "auto").strip().lower()
        if choice == "auto":
            if self.dynamodb_table:
                return "dynamodb"
            if self.rds_cluster_arn and self.rds_secret_arn:
                return "rds"
            return "json" if self.store_path else "memory"
        return choice

    def resolved_provider(self) -> str:
        choice = (self.provider or "auto").strip().lower()
        if choice != "auto":
            return choice
        if self.openai_api_key:
            return "openai"
        if self.bedrock_enabled or _has_aws_credentials():
            return "bedrock"
        return "heuristic"


def _has_aws_credentials() -> bool:
    return bool(
        os.getenv("AWS_ACCESS_KEY_ID")
        or os.getenv("AWS_PROFILE")
        or os.getenv("AWS_CONTAINER_CREDENTIALS_RELATIVE_URI")
        or os.getenv("AWS_WEB_IDENTITY_TOKEN_FILE")
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
