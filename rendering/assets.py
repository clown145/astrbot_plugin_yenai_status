from __future__ import annotations

import base64
import mimetypes
from pathlib import Path


class AssetBundle:
    """将本地模板资源转换为远程渲染可用的内联数据。"""

    def __init__(self, resource_dir: Path) -> None:
        self._resource_dir = resource_dir
        self.common_css = self._load_css("common.css")
        self.state_css = self._load_css("index.css")
        self.icons = {
            path.name: self.data_uri(path)
            for path in (resource_dir / "icon").iterdir()
            if path.is_file()
        }
        self.default_avatar = self.data_uri(resource_dir / "img" / "default_avatar.jpg")

    @staticmethod
    def data_uri(path: Path) -> str:
        mime_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        return AssetBundle.data_uri_from_bytes(path.read_bytes(), mime_type)

    @staticmethod
    def data_uri_from_bytes(content: bytes, mime_type: str) -> str:
        encoded = base64.b64encode(content).decode("ascii")
        return f"data:{mime_type};base64,{encoded}"

    def load_avatar(self, configured_path: str, base_dir: Path) -> str:
        if not configured_path:
            return self.default_avatar
        path = Path(configured_path).expanduser()
        if not path.is_absolute():
            path = base_dir / path
        if not path.is_file():
            raise FileNotFoundError(f"头像文件不存在: {path}")
        return self.data_uri(path)

    def _load_css(self, name: str) -> str:
        css = (self._resource_dir / "css" / name).read_text(encoding="utf-8")
        replacements = {
            'url("./font/FZB.woff")': f"url('{self.data_uri(self._resource_dir / 'font' / 'FZB.woff')}')",
            'url("./font/NZBZ.woff")': f"url('{self.data_uri(self._resource_dir / 'font' / 'NZBZ.woff')}')",
        }
        for source, target in replacements.items():
            css = css.replace(source, target)
        return css
