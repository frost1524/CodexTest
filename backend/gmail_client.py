from __future__ import annotations

import base64
import re
import time
from dataclasses import dataclass
from typing import Any, Dict, Optional

import requests


GMAIL_API_BASE = "https://gmail.googleapis.com/gmail/v1"
TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
EMAIL_PATTERN = re.compile(r"<([^>]+)>")


@dataclass
class GmailMessage:
    id: str
    thread_id: str
    subject: str
    sender: str
    recipient: str
    date: str
    snippet: str
    body: str
    attachment_filename: Optional[str]
    attachment_data: Optional[bytes]


class GmailClient:
    def __init__(self, client_id: str, client_secret: str, refresh_token: str, user_id: str = "me") -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self.refresh_token = refresh_token
        self.user_id = user_id
        self._access_token: Optional[str] = None
        self._token_expiry: float = 0.0

    def _ensure_token(self) -> str:
        now = time.time()
        if self._access_token and now < self._token_expiry - 30:
            return self._access_token
        payload = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "refresh_token": self.refresh_token,
            "grant_type": "refresh_token",
        }
        resp = requests.post(TOKEN_ENDPOINT, data=payload, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        self._access_token = data["access_token"]
        self._token_expiry = now + data.get("expires_in", 3600)
        return self._access_token

    def _headers(self) -> Dict[str, str]:
        return {"Authorization": f"Bearer {self._ensure_token()}"}

    def fetch_latest_dashboard_email(self, query: str) -> Optional[GmailMessage]:
        params = {"q": query, "maxResults": 1}
        search_url = f"{GMAIL_API_BASE}/users/{self.user_id}/messages"
        resp = requests.get(search_url, headers=self._headers(), params=params, timeout=30)
        resp.raise_for_status()
        items = resp.json().get("messages", [])
        if not items:
            return None
        message_id = items[0]["id"]
        return self._build_message(message_id)

    def _build_message(self, message_id: str) -> GmailMessage:
        url = f"{GMAIL_API_BASE}/users/{self.user_id}/messages/{message_id}"
        params = {"format": "full"}
        resp = requests.get(url, headers=self._headers(), params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        headers = {h["name"].lower(): h["value"] for h in data["payload"].get("headers", [])}
        subject = headers.get("subject", "(no subject)")
        sender = headers.get("from", "(unknown)")
        recipient = _extract_recipient(headers)
        date = headers.get("date", "")
        snippet = data.get("snippet", "")
        body = self._extract_body(data["payload"])
        filename, attachment_data = self._extract_first_csv_attachment(data)
        return GmailMessage(
            id=data["id"],
            thread_id=data["threadId"],
            subject=subject,
            sender=sender,
            recipient=recipient,
            date=date,
            snippet=snippet,
            body=body,
            attachment_filename=filename,
            attachment_data=attachment_data,
        )

    def _extract_body(self, payload: Dict[str, Any]) -> str:
        if "body" in payload and payload["body"].get("data"):
            return _decode_base64(payload["body"]["data"])
        for part in payload.get("parts", []) or []:
            mime = part.get("mimeType", "")
            if mime.startswith("text/plain"):
                return _decode_base64(part.get("body", {}).get("data", ""))
        for part in payload.get("parts", []) or []:
            nested = self._extract_body(part)
            if nested:
                return nested
        return ""

    def _extract_first_csv_attachment(self, message: Dict[str, Any]) -> tuple[Optional[str], Optional[bytes]]:
        payload = message.get("payload", {})
        queue = [payload]
        while queue:
            current = queue.pop()
            parts = current.get("parts", []) or []
            queue.extend(parts)
            body = current.get("body") or {}
            filename = current.get("filename")
            if filename and filename.lower().endswith(".csv"):
                if body.get("attachmentId"):
                    attachment = self._download_attachment(message["id"], body["attachmentId"])
                    return filename, attachment
                if body.get("data"):
                    return filename, base64.urlsafe_b64decode(body["data"] + "==")
            if parts and not filename:
                continue
        return None, None

    def _download_attachment(self, message_id: str, attachment_id: str) -> bytes:
        url = f"{GMAIL_API_BASE}/users/{self.user_id}/messages/{message_id}/attachments/{attachment_id}"
        resp = requests.get(url, headers=self._headers(), timeout=30)
        resp.raise_for_status()
        data = resp.json()
        return _decode_bytes(data.get("data", ""))


def _extract_recipient(headers: Dict[str, str]) -> str:
    delivered_to = headers.get("delivered-to")
    if delivered_to:
        return delivered_to
    raw_to = headers.get("to", "")
    match = EMAIL_PATTERN.search(raw_to)
    if match:
        return match.group(1)
    return raw_to or "(recipient unavailable)"


def _decode_base64(data: str) -> str:
    if not data:
        return ""
    return _decode_bytes(data).decode("utf-8", errors="replace")


def _decode_bytes(data: str) -> bytes:
    padded = data + "=="
    return base64.urlsafe_b64decode(padded)
