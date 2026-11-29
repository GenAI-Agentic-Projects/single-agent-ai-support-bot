from pydantic import SecretStr
import os

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "OpenText Support AI Agent"
    app_env: str = "development"
    opentext_base_url: str = "https://my.opentext.com"
    opentext_search_url: str = "https://idol-pro.itcs.softwaregrp.com/dah/"
    opentext_product_catalog_url: str = "https://my.opentext.com/support/products/"
    llm_provider: str = "openai"
    llm_model: str = "gpt-4o-mini"
    llm_api_key: SecretStr | None = None
    llm_base_url: str = "https://api.openai.com/v1"
    llm_timeout_seconds: float = 30.0
    llm_temperature: float = 0.1
    llm_max_output_tokens: int = 512
    langsmith_api_key: SecretStr | None = None
    langsmith_project: str = "opentext-support-agent"
    langsmith_tracing: bool = False
    langsmith_endpoint: str = "https://api.smith.langchain.com"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

if settings.langsmith_tracing:
    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_PROJECT"] = settings.langsmith_project
    os.environ["LANGCHAIN_ENDPOINT"] = settings.langsmith_endpoint
    if settings.langsmith_api_key is not None:
        os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key.get_secret_value()
