import unittest
from dataclasses import dataclass

from backend.analysis_agent import EmailAnalysisAgent
from backend.config import Settings


@dataclass
class FakeMessage:
    id: str = "msg-id"
    thread_id: str = "thread"
    subject: str = "Subject"
    sender: str = "sender@example.com"
    recipient: str = "receiver@example.com"
    date: str = "2025-09-11"
    snippet: str = "snippet"
    body: str = "body text"
    attachment_filename: str | None = "data.csv"
    attachment_data: bytes | None = b"csv"


class FakeGmailClient:
    def __init__(self, message):
        self._message = message
        self.calls = []

    def fetch_latest_dashboard_email(self, query: str):
        self.calls.append(query)
        return self._message


class FakeAnalyzer:
    def __init__(self, payload=None):
        self.calls = []
        self.payload = payload or {"analysis_text": "ok"}

    def analyze(self, csv_bytes, email_subject, email_body):
        self.calls.append((csv_bytes, email_subject, email_body))
        return self.payload


DUMMY_SETTINGS = Settings(
    gmail_client_id="id",
    gmail_client_secret="secret",
    gmail_refresh_token="refresh",
    openai_api_key="key",
    openai_model="gpt-5-mini",
)


class EmailAnalysisAgentTests(unittest.TestCase):
    def test_no_email_found(self):
        agent = EmailAnalysisAgent(
            settings=DUMMY_SETTINGS,
            gmail_client=FakeGmailClient(message=None),
            analyzer=FakeAnalyzer(),
        )
        result = agent.run("query text")
        self.assertEqual(result["status"], "no_email")
        self.assertIn("query text", result["message"])

    def test_email_without_attachment(self):
        message = FakeMessage(attachment_filename=None, attachment_data=None)
        gmail = FakeGmailClient(message=message)
        analyzer = FakeAnalyzer()
        agent = EmailAnalysisAgent(settings=DUMMY_SETTINGS, gmail_client=gmail, analyzer=analyzer)

        result = agent.run("test query")

        self.assertEqual(result["status"], "no_attachment")
        self.assertEqual(result["email"]["subject"], message.subject)
        self.assertEqual(result["email"]["recipient"], message.recipient)
        self.assertEqual(analyzer.calls, [])

    def test_successful_analysis(self):
        message = FakeMessage(attachment_data=b"csv-bytes")
        gmail = FakeGmailClient(message=message)
        analyzer = FakeAnalyzer(payload={"analysis_text": "analysis"})
        agent = EmailAnalysisAgent(settings=DUMMY_SETTINGS, gmail_client=gmail, analyzer=analyzer)

        result = agent.run("query")

        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["analysis"], {"analysis_text": "analysis"})
        self.assertEqual(result["email"]["recipient"], message.recipient)
        self.assertEqual(len(analyzer.calls), 1)
        args = analyzer.calls[0]
        self.assertEqual(args[0], b"csv-bytes")
        self.assertEqual(args[1], message.subject)
        self.assertEqual(args[2], message.body)


if __name__ == "__main__":
    unittest.main()
