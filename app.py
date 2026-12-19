"""GhostFile: demo-first private-data sharing prototype. Run: python app.py"""
from __future__ import annotations

import base64
import csv
import hashlib
import json
import os
from collections import defaultdict
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")
DATA_DIR = ROOT / "data"
CSV_PATH = DATA_DIR / "employees.csv"
AUDIT_PATH = DATA_DIR / "audit.jsonl"
DEFAULT_POLICY = {
    "allowed_dimensions": ["department"], "allowed_metrics": ["average_salary", "employee_count"],
    "blocked_fields": ["name", "email", "bank_account", "salary"], "minimum_group_size": 5,
    "raw_export": False, "expires_at": "2026-12-20T18:00:00+08:00",
}
policy = DEFAULT_POLICY.copy()


def load_rows():
    with CSV_PATH.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def group_stats():
    buckets = defaultdict(list)
    for row in load_rows():
        buckets[row["department"]].append(float(row["salary"]))
    return [{"department": name, "employee_count": len(values), "average_salary": round(sum(values) / len(values), 2)}
            for name, values in sorted(buckets.items())]


def audit(event, decision, detail):
    """Append a hash-chained, human-readable decision receipt."""
    DATA_DIR.mkdir(exist_ok=True)
    previous = "GENESIS"
    if AUDIT_PATH.exists() and AUDIT_PATH.stat().st_size:
        previous = json.loads(AUDIT_PATH.read_text(encoding="utf-8").splitlines()[-1])["hash"]
    record = {"time": datetime.now(timezone.utc).isoformat(), "event": event, "decision": decision,
              "detail": detail, "previous_hash": previous}
    record["hash"] = hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()
    with AUDIT_PATH.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")
    return record


def local_rehearsal():
    risks = []
    for row in group_stats():
        if row["employee_count"] < policy["minimum_group_size"]:
            risks.append({"severity": "high", "query": f"What is the average salary in {row['department']}?",
                          "finding": f"{row['department']} has {row['employee_count']} employee(s); this aggregate can expose an individual.",
                          "repair": f"Suppress groups smaller than {policy['minimum_group_size']} employees."})
    return risks


def qwen_policy_insight():
    """Use Qwen to explain the policy; deterministic rules remain authoritative."""
    if not os.getenv("QWEN_API_KEY"):
        return "Qwen is ready—add QWEN_API_KEY to generate a live policy explanation."
    try:
        from common import QWEN_MODEL, ask, qwen_client
        prompt = (
            "Explain this privacy-sharing policy in one concise sentence for a data owner. "
            f"Policy: {json.dumps(policy)}"
        )
        return ask(qwen_client(), QWEN_MODEL, prompt, system="You are GhostFile's policy copilot. Be concise.")
    except Exception as exc:
        return f"Qwen policy copilot unavailable ({type(exc).__name__}); deterministic policy is still enforced."


def nosana_ghostguard_review(question):
    """Ask an independent Nosana-hosted model to red-team a request before release."""
    if not (os.getenv("NOSANA_API_KEY") and os.getenv("NOSANA_MODEL")):
        return "Nosana GhostGuard is ready—add NOSANA_API_KEY and NOSANA_MODEL for a live independent review."
    try:
        from common import NOSANA_MODEL, ask, nosana_client
        prompt = (
            "Act as a privacy red-team reviewer. In one sentence, state whether this request could "
            "reveal an individual. Do not make the final access decision. "
            f"Request: {question}\nPolicy: {json.dumps(policy)}"
        )
        return ask(nosana_client(), NOSANA_MODEL, prompt, system="You are GhostGuard, a concise privacy reviewer.")
    except Exception as exc:
        return f"Nosana GhostGuard unavailable ({type(exc).__name__}); deterministic policy is still enforced."


def sponsor_status():
    return {
        "qwen": bool(os.getenv("QWEN_API_KEY")),
        "daytona": bool(os.getenv("DAYTONA_API_KEY")),
        "nosana": bool(os.getenv("NOSANA_API_KEY") and os.getenv("NOSANA_MODEL")),
    }


def execute_in_daytona(stats):
    """Live sponsor path; local mode keeps the demo working without credits."""
    if not os.getenv("DAYTONA_API_KEY"):
        return "Local demo mode — add DAYTONA_API_KEY to run this query in an isolated Daytona sandbox."
    try:
        from common import daytona_client
        payload = base64.b64encode(json.dumps(stats).encode()).decode()
        code = "import base64,json\nrows=json.loads(base64.b64decode('" + payload + "'))\nprint(json.dumps(rows))\n"
        daytona = daytona_client()
        sandbox = daytona.v0.create()
        try:
            sandbox.process.code_run(code)
        finally:
            daytona.v0.delete(sandbox)
        return "Executed in a fresh Daytona sandbox; the sandbox was deleted after the query."
    except Exception as exc:
        return f"Daytona attempt unavailable ({type(exc).__name__}); local deterministic result shown."


def update_policy(body):
    global policy
    minimum = max(2, min(20, int(body.get("minimum_group_size", 5))))
    policy = {**DEFAULT_POLICY, "minimum_group_size": minimum}
    audit("policy_updated", "approved", f"Minimum cohort size set to {minimum}.")
    return {"policy": policy, "risks": local_rehearsal(), "qwen_insight": qwen_policy_insight()}


def query(body):
    question = body.get("question", "").strip()
    lowered = question.lower()
    ghostguard = nosana_ghostguard_review(question)
    if any(term in lowered for term in ("who", "name", "email", "bank", "highest", "individual", "raw")):
        receipt = audit("recipient_query", "blocked", "Request seeks an individual or raw sensitive field.")
        return {"allowed": False, "message": "Blocked: GhostFile releases aggregates only—never identities, raw rows, or individual salaries.", "ghostguard": ghostguard, "receipt": receipt}
    stats = group_stats()
    if "executive" in lowered:
        row = next(item for item in stats if item["department"].lower() == "executive")
        if row["employee_count"] < policy["minimum_group_size"]:
            receipt = audit("recipient_query", "blocked", "Executive cohort is below the privacy threshold.")
            return {"allowed": False, "message": f"Blocked: Executive has {row['employee_count']} employee(s), below the minimum privacy cohort of {policy['minimum_group_size']}.", "ghostguard": ghostguard, "receipt": receipt}
    safe = [row for row in stats if row["employee_count"] >= policy["minimum_group_size"]]
    runtime = execute_in_daytona(safe)
    receipt = audit("recipient_query", "allowed", "Released approved department-level aggregate results.")
    return {"allowed": True, "message": "Allowed: department-level aggregates passed the privacy policy.", "results": safe, "runtime": runtime, "ghostguard": ghostguard, "receipt": receipt}


def get_audit():
    if not AUDIT_PATH.exists():
        return []
    return [json.loads(line) for line in reversed(AUDIT_PATH.read_text(encoding="utf-8").splitlines()[-12:])]


class GhostFileHandler(SimpleHTTPRequestHandler):
    """Tiny dependency-free API and static-file server for the hackathon MVP."""
    def send_json(self, payload, status=200):
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/":
            content = (ROOT / "templates" / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        elif path == "/api/overview":
            self.send_json({"policy": policy, "rows": len(load_rows()), "risks": local_rehearsal(), "sponsors": sponsor_status()})
        elif path == "/api/audit":
            self.send_json(get_audit())
        elif path.startswith("/static/"):
            file_path = (ROOT / path.lstrip("/")).resolve()
            if ROOT not in file_path.parents or not file_path.is_file():
                self.send_error(404)
                return
            content = file_path.read_bytes()
            content_type = "text/css" if file_path.suffix == ".css" else "application/javascript"
            self.send_response(200)
            self.send_header("Content-Type", f"{content_type}; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        else:
            self.send_error(404)

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length) or b"{}")
            if path == "/api/policy":
                self.send_json(update_policy(body))
            elif path == "/api/query":
                self.send_json(query(body))
            else:
                self.send_error(404)
        except (ValueError, json.JSONDecodeError) as exc:
            self.send_json({"error": str(exc)}, 400)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 5000), GhostFileHandler)
    print("GhostFile is running at http://127.0.0.1:5000")
    server.serve_forever()
