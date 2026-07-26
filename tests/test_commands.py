from astrbot_plugin_yenai_status.main import (
    STATUS_COMMAND_ALIASES,
    has_status_command_arguments,
    is_pro_status_command,
)


def test_status_command_aliases():
    assert set(STATUS_COMMAND_ALIASES) == {"zt", "状态pro", "状态p", "ztp"}
    assert not is_pro_status_command("状态")
    assert not is_pro_status_command("zt")
    assert is_pro_status_command("状态pro")
    assert is_pro_status_command("状态p")
    assert is_pro_status_command("ztp")
    assert is_pro_status_command("#状态p")
    assert is_pro_status_command("#状态p extra")


def test_status_command_parsing_is_empty_safe_and_token_based():
    assert not is_pro_status_command("")
    assert not is_pro_status_command("   ")
    assert not is_pro_status_command("状态 extra 状态p")
    assert has_status_command_arguments("状态 extra")
    assert not has_status_command_arguments("状态")
