from __future__ import annotations

import json
import tempfile
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
from openai import OpenAI


@dataclass
class DataPreview:
    filename: str
    shape: tuple[int, int]
    columns: List[str]
    head: List[Dict[str, Any]]


class OpenAIAnalyzer:
    def __init__(self, api_key: str, model: str = "gpt-5-mini") -> None:
        self.client = OpenAI(api_key=api_key)
        self.model = model

    def analyze(self, csv_bytes: bytes, email_subject: str, email_body: str) -> Dict[str, Any]:
        preview = self._build_preview(csv_bytes)
        file_id = self._upload_csv(csv_bytes, preview.filename)
        prompt = self._build_prompt(preview, email_subject, email_body)
        response = self.client.responses.create(
            model=self.model,
            input=[
                {
                    "role": "user",
                    "content": [
                        {"type": "input_text", "text": prompt},
                    ],
                }
            ],
            tools=[
                {
                    "type": "code_interpreter",
                    "container": {"type": "auto", "file_ids": [file_id]},
                }
            ],
        )
        analysis_text = _extract_response_text(response)
        return {
            "preview": preview.__dict__,
            "analysis_text": analysis_text,
            "raw_response": json.loads(response.model_dump_json()),
        }

    def _build_preview(self, csv_bytes: bytes) -> DataPreview:
        df = pd.read_csv(BytesIO(csv_bytes))
        head_df = df
        clean_head = head_df.where(pd.notnull(head_df), None)
        head_records = clean_head.to_dict(orient="records")
        return DataPreview(
            filename="dashboard_data.csv",
            shape=(df.shape[0], df.shape[1]),
            columns=[str(col) for col in df.columns],
            head=head_records,
        )

    def _upload_csv(self, csv_bytes: bytes, filename: str) -> str:
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp:
            tmp.write(csv_bytes)
            tmp.flush()
            temp_name = tmp.name
        try:
            with open(temp_name, "rb") as handle:
                uploaded = self.client.files.create(file=handle, purpose="user_data")
            return uploaded.id
        finally:
            Path(temp_name).unlink(missing_ok=True)

    def _build_prompt(self, preview: DataPreview, subject: str, body: str) -> str:
        return (
            "You are an analytics assistant. The user has forwarded a daily dashboard email.\n"
            f"Email subject: {subject}\n"
            f"Email body:\n{body}\n\n"
            "The attached CSV contains the detailed metrics. Use the code interpreter tool to: \n"
            f"CSV preview (all {preview.shape[0]} rows; shape={preview.shape}): {preview.head}\n"
            "1. Load the CSV that accompanies this request.\n"
            "2. Produce a concise summary of key insights (growth/decline, anomalies).\n"
            "3. Highlight any metrics that require attention.\n"
            "4. Under the exact header '- Suggested Action', provide one specific next action.\n"
            "Output should be markdown bullets. IMPORTANT: The action section MUST use the exact header '- Suggested Action' (not 'Next Action', 'Recommendation', or any other variation)."
        )


def _extract_response_text(response: Any) -> str:
    if hasattr(response, "output_text") and response.output_text:
        return response.output_text
    try:
        data = response.model_dump()
        outputs = data.get("output", [])
        chunks: List[str] = []
        for item in outputs:
            for content in item.get("content", []):
                if content.get("type") == "output_text":
                    chunks.append(content.get("text", ""))
        if chunks:
            return "\n".join(chunks)
    except Exception:
        pass
    return "No analysis text returned."
