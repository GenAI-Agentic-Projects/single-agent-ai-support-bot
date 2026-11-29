from app.config import Settings


def test_settings_load_environment_and_defaults(monkeypatch) -> None:
    monkeypatch.setenv("APP_NAME", "Test Support Agent")

    settings = Settings(_env_file=None)

    assert settings.app_name == "Test Support Agent"
    assert settings.app_env == "development"
    assert settings.opentext_base_url == "https://my.opentext.com"
    assert settings.opentext_product_catalog_url == "https://my.opentext.com/support/products/"
    assert settings.opentext_search_url == "https://idol-pro.itcs.softwaregrp.com/dah/"