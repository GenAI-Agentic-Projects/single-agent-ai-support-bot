from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "OpenText Support AI Agent"
    app_env: str = "development"
    opentext_base_url: str = "https://my.opentext.com/support/products/"
    opentext_search_url: str = "https://idol-pro.itcs.softwaregrp.com/dah/"
    opentext_product_catalog_url: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()