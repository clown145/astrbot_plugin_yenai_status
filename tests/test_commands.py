from astrbot_plugin_yenai_status.main import (
    STATUS_COMMAND_ALIASES,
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
