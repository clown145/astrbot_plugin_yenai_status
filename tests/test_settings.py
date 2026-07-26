from astrbot_plugin_yenai_status.settings import Settings


def test_settings_defaults_and_robust_scalar_parsing():
    settings = Settings.from_mapping(
        {
            "status_admin_only": "false",
            "monitor_admin_only": "yes",
            "background": {
                "url": None,
                "cache_entries": "bad",
                "cache_mb": "64",
            },
            "render": {"timeout": "nan", "queue_timeout": "3.5"},
        },
    )

    assert settings.status_admin_only is False
    assert settings.monitor_admin_only is True
    assert settings.background_cache_entries == 16
    assert settings.background_cache_mb == 64
    assert settings.background_url == "https://t.alcy.cc/mp"
    assert settings.render_timeout == 45.0
    assert settings.render_queue_timeout == 3.5
