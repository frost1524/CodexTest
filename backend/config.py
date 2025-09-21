from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict

API_KEYS_FILE = Path(__file__).resolve().parent.parent / "apikeys.txt"


def _parse_api_file(path: Path) -> Dict[str, str]:
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8")
    kv_pairs = re.findall(r"([A-Za-z0-9 _-]+):\s*([^\n\r]+)", text)
    result: Dict[str, str] = {}
    for key, value in kv_pairs:
        normalized = key.strip().lower().replace(" ", "_")
        result[normalized] = value.strip()
    return result


def _env_or(data: Dict[str, str], key: str, env_name: str | None = None) -> str | None:
    env_key = env_name or key.upper()
    if env_key in os.environ and os.environ[env_key].strip():
        return os.environ[env_key].strip()
    return data.get(key)


@dataclass
class Settings:
    gmail_client_id: str
    gmail_client_secret: str
    gmail_refresh_token: str
    openai_api_key: str
    openai_model: str

    @classmethod
    def load(cls) -> "Settings":
        parsed = _parse_api_file(API_KEYS_FILE)
        gmail_client_id = _env_or(parsed, "client_id", "GMAIL_CLIENT_ID")
        gmail_client_secret = _env_or(parsed, "client_secret", "GMAIL_CLIENT_SECRET")
        gmail_refresh_token = _env_or(parsed, "refresh_token", "GMAIL_REFRESH_TOKEN")
        openai_api_key = _env_or(parsed, "api_key", "OPENAI_API_KEY")
        openai_model = _env_or(parsed, "openai_model", "OPENAI_MODEL") or "gpt-5-mini"

        missing = {
            "gmail_client_id": gmail_client_id,
            "gmail_client_secret": gmail_client_secret,
            "gmail_refresh_token": gmail_refresh_token,
            "openai_api_key": openai_api_key,
        }
        missing_keys = [name for name, value in missing.items() if not value]
        if missing_keys:
            raise RuntimeError(
                "Missing required configuration keys: " + ", ".join(missing_keys)
            )
        return cls(
            gmail_client_id=gmail_client_id or "",
            gmail_client_secret=gmail_client_secret or "",
            gmail_refresh_token=gmail_refresh_token or "",
            openai_api_key=openai_api_key or "",
            openai_model=openai_model or "gpt-4o-mini",
        )
