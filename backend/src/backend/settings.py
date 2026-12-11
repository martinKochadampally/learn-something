"""Runtime settings shared by CLI invocations."""

from dataclasses import dataclass
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


@dataclass(frozen=True)
class IngestionProvider:
    name: str
    model: str
    endpoint: str
    api_key: SecretStr | None
    token_limit_parameter: str


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    llm_provider: Literal["deepseek", "openai"] = "deepseek"
    deepseek_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None

    def ingestion_provider(self, wiki_config: dict) -> IngestionProvider:
        match self.llm_provider:
            case "deepseek":
                return IngestionProvider(
                    "deepseek", wiki_config["model"], "https://api.deepseek.com/chat/completions",
                    self.deepseek_api_key, "max_tokens",
                )
            case "openai":
                return IngestionProvider(
                    "openai", wiki_config["openai_model"], "https://api.openai.com/v1/chat/completions",
                    self.openai_api_key, "max_completion_tokens",
                )
