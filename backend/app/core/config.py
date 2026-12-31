from functools import lru_cache

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        env_ignore_empty=True,
        extra="ignore",
    )

    app_name: str = "ChainShield AI API"
    app_env: str = "development"
    app_version: str = "0.4.0"
    app_secret_key: SecretStr = SecretStr("")

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "chainshield"
    postgres_user: str = "chainshield"
    postgres_password: SecretStr = SecretStr("")

    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_username: str = "neo4j"
    neo4j_password: SecretStr = SecretStr("")

    valkey_host: str = "localhost"
    valkey_port: int = 6379
    valkey_password: SecretStr = SecretStr("")

    tron_rpc_url: str = "https://api.trongrid.io"
    tron_api_key: SecretStr = SecretStr("")
    tron_rpc_timeout_seconds: float = 10.0

    ethereum_rpc_url: str = "https://ethereum-rpc.publicnode.com"
    ethereum_rpc_timeout_seconds: float = 10.0
    ethereum_ingestion_enabled: bool = False
    ethereum_ingestion_start_block: int | None = Field(default=None, ge=0)
    ethereum_ingestion_poll_seconds: float = Field(default=5.0, gt=0)
    ethereum_ingestion_confirmations: int = Field(default=12, ge=1)
    ethereum_ingestion_max_reorg_depth: int = Field(default=64, ge=1)

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.app_env.lower() == "production":
            required = {
                "APP_SECRET_KEY": self.app_secret_key.get_secret_value(),
                "POSTGRES_PASSWORD": self.postgres_password.get_secret_value(),
                "NEO4J_PASSWORD": self.neo4j_password.get_secret_value(),
                "VALKEY_PASSWORD": self.valkey_password.get_secret_value(),
            }
            weak_values = [name for name, value in required.items() if len(value) < 32]
            if weak_values:
                names = ", ".join(weak_values)
                raise ValueError(f"Production secrets must contain at least 32 characters: {names}")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
