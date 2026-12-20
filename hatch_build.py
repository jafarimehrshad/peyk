"""Include Peyk's Telegram app credentials in a release wheel when provided."""

import json
import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class CustomBuildHook(BuildHookInterface):
    _credentials_dir: TemporaryDirectory | None = None

    def initialize(self, version: str, build_data: dict) -> None:
        if version == "editable":
            return
        api_id = os.environ.get("PEYK_TELEGRAM_API_ID")
        api_hash = os.environ.get("PEYK_TELEGRAM_API_HASH")
        if api_id is None and api_hash is None:
            return
        api_id = (api_id or "").strip()
        api_hash = (api_hash or "").strip().lower()
        if not re.fullmatch(r"[1-9][0-9]{0,9}", api_id) or int(api_id) > 2**31 - 1:
            raise ValueError("Set PEYK_TELEGRAM_API_ID to Peyk's Telegram application ID.")
        if not re.fullmatch(r"[0-9a-f]{32}", api_hash):
            raise ValueError("Set PEYK_TELEGRAM_API_HASH to Peyk's 32-character API hash.")

        self._credentials_dir = TemporaryDirectory(prefix="peyk-build-")
        path = Path(self._credentials_dir.name) / "telegram_app.json"
        path.write_text(json.dumps({"api_id": int(api_id), "api_hash": api_hash}), encoding="utf-8")
        build_data["force_include"][str(path)] = "peyk/telegram_app.json"

    def finalize(self, version: str, build_data: dict, artifact_path: str) -> None:
        if self._credentials_dir is not None:
            self._credentials_dir.cleanup()
            self._credentials_dir = None
