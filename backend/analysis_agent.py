from __future__ import annotations

from typing import Any, Dict

from .config import Settings
from .gmail_client import GmailClient, GmailMessage
from .openai_analyzer import OpenAIAnalyzer


class EmailAnalysisAgent:
    def __init__(
        self,
        settings: Settings | None = None,
        gmail_client: GmailClient | None = None,
        analyzer: OpenAIAnalyzer | None = None,
    ) -> None:
        self.settings = settings or Settings.load()
        self.gmail = gmail_client or GmailClient(
            client_id=self.settings.gmail_client_id,
            client_secret=self.settings.gmail_client_secret,
            refresh_token=self.settings.gmail_refresh_token,
        )
        self.analyzer = analyzer or OpenAIAnalyzer(
            api_key=self.settings.openai_api_key,
            model=self.settings.openai_model,
        )

    def fetch_email(self, query: str) -> GmailMessage | None:
        return self.gmail.fetch_latest_dashboard_email(query)

    def analyze_message(self, message: GmailMessage) -> Dict[str, Any]:
        if not message.attachment_data:
            raise ValueError("Email is missing CSV attachment data.")
        return self.analyzer.analyze(
            csv_bytes=message.attachment_data,
            email_subject=message.subject,
            email_body=message.body,
        )

    def serialize_email(self, message: GmailMessage) -> Dict[str, Any]:
        return {
            "id": message.id,
            "subject": message.subject,
            "sender": message.sender,
            "recipient": message.recipient,
            "date": message.date,
            "snippet": message.snippet,
            "body": message.body,
            "attachment_filename": message.attachment_filename,
        }

    def run(self, query: str) -> Dict[str, Any]:
        message = self.fetch_email(query)
        if not message:
            return {"status": "no_email", "message": f"No email matched query '{query}'."}

        email_payload = self.serialize_email(message)

        if not message.attachment_data:
            return {
                "status": "no_attachment",
                "message": "Email found but no CSV attachment located.",
                "email": email_payload,
            }

        analysis = self.analyze_message(message)
        return {
            "status": "ok",
            "email": email_payload,
            "analysis": analysis,
        }
