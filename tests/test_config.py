from app.config import get_settings

def test_settings_default_values():
    settings = get_settings()
    assert settings.APP_NAME == "学历证书全国核验查询系统"
    assert settings.RATE_LIMIT_PER_MINUTE == 20
    assert len(settings.HMAC_SECRET_KEY) >= 16
    assert len(settings.AES_SECRET_KEY) >= 16
