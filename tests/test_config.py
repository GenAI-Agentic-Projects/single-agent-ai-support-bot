from app.config import Settings


def test_application_configuration_loads_defaults():
    settings = Settings(_env_file=None)

    assert settings.app_name
    assert settings.app_env == "development"
    assert settings.langsmith_project
    assert settings.opentext_base_url == "https://my.opentext.com"
    assert settings.opentext_product_catalog_url == "https://my.opentext.com/support/products/"
    assert settings.opentext_search_url == "https://idol-pro.itcs.softwaregrp.com/dah/"