"""Runtime settings shared by CLI invocations."""

from pathlib import Path
from typing import cast, Literal

from pydantic import field_validator, PositiveInt, SecretStr
from pydantic_settings import BaseSettings, DotEnvSettingsSource, SettingsConfigDict


Provider = Literal["deepseek", "openai", "ollama"]
ModelRole = Literal["primary", "secondary"]

_DEFAULT_MODELS = {
    "deepseek": "deepseek-flash",
    "openai": "gpt-5-mini",
    "ollama": "mistral:latest",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", env_ignore_empty=True, extra="ignore",
    )

    primary_model: str | None = None
    primary_api_key: SecretStr | None = None
    primary_url: str | None = None
    secondary_model: str | None = None
    secondary_api_key: SecretStr | None = None
    secondary_url: str | None = None
    chat_model_role: ModelRole = "secondary"
    ollama_url: str = "http://localhost:11434"
    max_pages_per_folder: PositiveInt = 20
    deepseek_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    library_path: Path = Path.home() / ".local/share/llm-wiki"
    usage_log_path: Path = Path.home() / ".local/state/llm-wiki/usage.jsonl"

    @classmethod
    def settings_customise_sources(cls, settings_cls, init_settings, env_settings,
                                   dotenv_settings, file_secret_settings):
        # Running from the repository root should use the backend's dotenv
        # file when there is no dotenv file in the working directory.
        if dotenv_settings.env_file == ".env" and not Path(".env").is_file():
            candidate = Path("backend/.env")
            if candidate.is_file():
                dotenv_settings = DotEnvSettingsSource(settings_cls, env_file=candidate)
        return init_settings, env_settings, dotenv_settings, file_secret_settings

    @field_validator("primary_model", "secondary_model")
    @classmethod
    def validate_model(cls, selection: str | None) -> str | None:
        if selection is None:
            return None
        provider, separator, model = selection.strip().partition(":")
        if provider not in _DEFAULT_MODELS or (separator and not model.strip()):
            raise ValueError("Use provider:model or a provider name (deepseek, openai, ollama).")
        return selection.strip()

    def configured_role(self, role: ModelRole) -> ModelRole:
        if role == "primary" and not self.primary_model:
            return "secondary"
        if role == "secondary" and not self.secondary_model:
            return "primary"
        return role

    def model_for(self, role: ModelRole) -> tuple[Provider, str]:
        role = self.configured_role(role)
        selection = self.primary_model if role == "primary" else self.secondary_model
        if selection is None:
            raise ValueError("Set PRIMARY_MODEL or SECONDARY_MODEL in .env, backend/.env, or the environment.")
        provider, _, model = selection.partition(":")
        return cast(Provider, provider), model.strip() or _DEFAULT_MODELS[provider]
