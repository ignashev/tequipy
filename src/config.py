"""Application configuration loaded from environment variables."""

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment / .env file."""

    # Provider: lmstudio | ollama | openai | anthropic
    llm_provider: str = Field(default="lmstudio", alias="LLM_PROVIDER")

    # LM Studio (OpenAI-compatible, local)
    lm_studio_base_url: str = Field(default="http://localhost:1234/v1", alias="LM_STUDIO_BASE_URL")
    lm_studio_model: str = Field(default="qwen/qwen3-6-35b-a3b", alias="LM_STUDIO_MODEL")

    # Ollama (OpenAI-compatible, local)
    ollama_base_url: str = Field(default="http://localhost:11434/v1", alias="OLLAMA_BASE_URL")
    ollama_model: str = Field(default="llama3.2", alias="OLLAMA_MODEL")

    # OpenAI
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4o-mini", alias="OPENAI_MODEL")

    # Anthropic
    anthropic_api_key: str = Field(default="", alias="ANTHROPIC_API_KEY")
    anthropic_model: str = Field(default="claude-haiku-4-5-20251001", alias="ANTHROPIC_MODEL")

    # Shared
    max_steps: int = Field(default=10, alias="MAX_STEPS")
    data_dir: str = Field(default="./data", alias="DATA_DIR")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    log_file: str = Field(default="", alias="LOG_FILE")

    model_config = {"env_file": ".env", "populate_by_name": True}


def get_settings() -> Settings:
    return Settings()
