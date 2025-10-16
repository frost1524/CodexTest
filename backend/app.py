from __future__ import annotations

import os
import logging
import re
import threading
import uuid
from copy import deepcopy
from typing import Dict, Optional

from flask import Flask, jsonify, request

from .analysis_agent import EmailAnalysisAgent

logging.basicConfig(level=logging.INFO)

app = Flask(__name__, static_folder="../frontend", static_url_path="")

DEFAULT_SUBJECT = "Uber - Daily Metrics Report - 2025-10-16"
DEFAULT_QUERY = f'subject:"{DEFAULT_SUBJECT}" has:attachment filename:csv'
_SUBJECT_PATTERN = re.compile(r'subject:"(?P<subject>[^\"]+)"', re.IGNORECASE)

_JOBS: Dict[str, Dict] = {}
_JOBS_LOCK = threading.Lock()


# Simple lazy initialization without expensive caching
_AGENT_INSTANCE: Optional[EmailAnalysisAgent] = None
_AGENT_LOCK = threading.Lock()


def _get_agent() -> EmailAnalysisAgent:
    global _AGENT_INSTANCE
    if _AGENT_INSTANCE is None:
        with _AGENT_LOCK:
            if _AGENT_INSTANCE is None:
                _AGENT_INSTANCE = EmailAnalysisAgent()
    return _AGENT_INSTANCE


def _agent() -> EmailAnalysisAgent:
    return _get_agent()


def _build_query_from_subject(subject: str) -> str:
    trimmed = subject.strip()
    if not trimmed:
        return DEFAULT_QUERY
    return f'subject:"{trimmed}" has:attachment filename:csv'


def _subject_from_query(query: str) -> str:
    match = _SUBJECT_PATTERN.search(query)
    if match:
        return match.group("subject")
    return DEFAULT_SUBJECT


def _job_snapshot(job_id: str) -> Optional[Dict]:
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        return deepcopy(job) if job else None


def _update_job(job_id: str, updater) -> None:
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        if job:
            updater(job)


def _set_step(job_id: str, step_id: str, status: str, detail: Optional[str] = None) -> None:
    def _updater(job: Dict) -> None:
        for step in job["steps"]:
            if step["id"] == step_id:
                step["status"] = status
                if detail is not None:
                    if detail:
                        step["detail"] = detail
                    else:
                        step.pop("detail", None)
                break

    _update_job(job_id, _updater)


def _complete_job(job_id: str, result: Dict, error: Optional[str] = None) -> None:
    def _updater(job: Dict) -> None:
        job["result"] = result
        job["error"] = error
        job["status"] = "completed" if result.get("status") != "error" else "error"

    _update_job(job_id, _updater)


def _mark_remaining_steps(job_id: str, statuses: Dict[str, str]) -> None:
    def _updater(job: Dict) -> None:
        for step in job["steps"]:
            if step["id"] in statuses:
                step["status"] = statuses[step["id"]]

    _update_job(job_id, _updater)


def _create_job(subject_label: str, query: str) -> Dict:
    job_id = uuid.uuid4().hex
    job = {
        "id": job_id,
        "status": "running",
        "subject": subject_label,
        "query": query,
        "steps": [
            {"id": "search", "label": "Searching Gmail", "status": "pending"},
            {"id": "download", "label": "Retrieving CSV attachment", "status": "pending"},
            {"id": "analyze", "label": "Generating GPT analysis", "status": "pending"},
        ],
        "email": None,
        "result": None,
        "error": None,
    }
    with _JOBS_LOCK:
        _JOBS[job_id] = job
    threading.Thread(target=_run_job, args=(job_id,), daemon=True).start()
    return job


def _run_job(job_id: str) -> None:
    agent = _agent()
    job = _job_snapshot(job_id)
    if not job:
        return
    query = job["query"]
    current_step = None
    try:
        current_step = "search"
        _set_step(job_id, current_step, "in_progress", "Querying Gmail API?")
        message = agent.fetch_email(query)
        if not message:
            _set_step(job_id, current_step, "failed", "No matching email found.")
            _mark_remaining_steps(job_id, {"download": "skipped", "analyze": "skipped"})
            result = {"status": "no_email", "message": f"No email matched query '{query}'."}
            _complete_job(job_id, result)
            return

        email_payload = agent.serialize_email(message)
        _update_job(job_id, lambda j: j.update({"email": email_payload}))
        _set_step(
            job_id,
            current_step,
            "completed",
            f"Found message from {email_payload.get('sender', '(unknown)')}.",
        )

        current_step = "download"
        _set_step(job_id, current_step, "in_progress", "Downloading attachment data?")
        if not message.attachment_data:
            _set_step(job_id, current_step, "failed", "Email did not include a CSV attachment.")
            _mark_remaining_steps(job_id, {"analyze": "skipped"})
            result = {
                "status": "no_attachment",
                "message": "Email found but no CSV attachment located.",
                "email": email_payload,
            }
            _complete_job(job_id, result)
            return

        _set_step(job_id, current_step, "completed", email_payload.get("attachment_filename"))

        current_step = "analyze"
        _set_step(job_id, current_step, "in_progress", "OpenAI code interpreter running (Python sandbox)?")
        analysis = agent.analyze_message(message)
        _set_step(job_id, current_step, "completed", "GPT insights ready.")
        result = {
            "status": "ok",
            "email": email_payload,
            "analysis": analysis,
        }
        _complete_job(job_id, result)
    except Exception as exc:  # pragma: no cover - background failure safety
        logging.exception("Job %s failed", job_id)
        if current_step:
            _set_step(job_id, current_step, "failed", "Unexpected error.")
        remaining = {step_id: "skipped" for step_id in ["search", "download", "analyze"] if step_id != current_step}
        if remaining:
            _mark_remaining_steps(job_id, remaining)
        result = {"status": "error", "message": str(exc)}
        _complete_job(job_id, result, error=str(exc))


@app.route("/api/run-analysis", methods=["POST"])
def run_analysis() -> tuple:
    payload = request.get_json(silent=True) or {}
    subject = payload.get("subject")
    if subject is not None:
        query = _build_query_from_subject(subject)
        subject_label = subject.strip() or DEFAULT_SUBJECT
    else:
        query = payload.get("query", DEFAULT_QUERY)
        subject_label = _subject_from_query(query)

    app.logger.info("Starting analysis job for subject '%s'", subject_label)
    job = _create_job(subject_label, query)
    return jsonify(job), 202


@app.route("/api/job-status/<job_id>", methods=["GET"])
def job_status(job_id: str) -> tuple:
    snapshot = _job_snapshot(job_id)
    if not snapshot:
        return jsonify({"error": "Job not found"}), 404
    return jsonify(snapshot)


@app.route("/health")
def health_check():
    """Fast health check endpoint for deployment monitoring"""
    return jsonify({"status": "healthy", "service": "email-analysis"}), 200


@app.route("/")
def index() -> str:
    return app.send_static_file("index.html")


def create_app():
    """Application factory for production deployment"""
    return app


if __name__ == "__main__":  # pragma: no cover - manual execution path
    # For development only
    debug_mode = os.environ.get("FLASK_DEBUG", "false").lower() in ["true", "1", "yes"]
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=debug_mode)
