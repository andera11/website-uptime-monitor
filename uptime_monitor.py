"""
Website Uptime Monitor
-----------------------
Checks whether a website is reachable and posts an alert to Discord
whenever the site's status changes (online <-> down).

Configuration is provided entirely via environment variables:
    WEBSITE_URL         - the URL to monitor (required)
    DISCORD_WEBHOOK_URL - the Discord webhook to post alerts to (required)

The previous status is persisted to status.json so that alerts are only
sent when the status actually changes between runs.
"""

import os
import json
import sys
from datetime import datetime, timezone
from typing import Optional

import requests

# Load variables from a local .env file if python-dotenv is installed and
# the file exists. In GitHub Actions, secrets are injected directly as
# environment variables, so this is a no-op there.
try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

# Path to the file used to remember the last known status between runs.
STATUS_FILE = "status.json"

# How long to wait for the website to respond before treating it as down.
REQUEST_TIMEOUT_SECONDS = 10


def load_previous_status(path: str) -> Optional[str]:
    """Read the last known status ('online' or 'down') from disk.

    Returns None if the file doesn't exist yet or can't be parsed,
    which is treated as "no previous status known" (first run).
    """
    if not os.path.exists(path):
        return None

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("status")
    except (json.JSONDecodeError, OSError) as exc:
        # A corrupted or unreadable status file shouldn't crash the monitor;
        # just treat it as unknown and continue.
        print(f"Warning: could not read {path}: {exc}", file=sys.stderr)
        return None


def save_status(path: str, status: str, checked_at: str) -> None:
    """Persist the current status so the next run can detect a change."""
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"status": status, "checked_at": checked_at}, f, indent=2)
    except OSError as exc:
        print(f"Warning: could not write {path}: {exc}", file=sys.stderr)


def check_website(url: str) -> dict:
    """Check whether the website is reachable.

    Returns a dict with:
        status        - "online" or "down"
        status_code   - HTTP status code, or None if the request failed
        detail        - human-readable status code or error message
        response_time - elapsed time in seconds (float), or None on failure
    """
    try:
        response = requests.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
        response_time = response.elapsed.total_seconds()

        # 200-399 is treated as reachable/online; 400+ is treated as down.
        if 200 <= response.status_code < 400:
            return {
                "status": "online",
                "status_code": response.status_code,
                "detail": f"HTTP {response.status_code}",
                "response_time": response_time,
            }
        else:
            return {
                "status": "down",
                "status_code": response.status_code,
                "detail": f"HTTP {response.status_code}",
                "response_time": response_time,
            }

    except requests.exceptions.Timeout:
        return {
            "status": "down",
            "status_code": None,
            "detail": f"Request timed out after {REQUEST_TIMEOUT_SECONDS}s",
            "response_time": None,
        }
    except requests.exceptions.ConnectionError as exc:
        return {
            "status": "down",
            "status_code": None,
            "detail": f"Connection failed: {exc}",
            "response_time": None,
        }
    except requests.exceptions.RequestException as exc:
        # Catch-all for any other requests-related failure (bad URL, SSL, etc).
        return {
            "status": "down",
            "status_code": None,
            "detail": f"Request error: {exc}",
            "response_time": None,
        }


def send_discord_alert(webhook_url: str, website_url: str, result: dict, timestamp: str) -> None:
    """Post a status-change alert to Discord via the configured webhook."""
    emoji = "🟢" if result["status"] == "online" else "🔴"
    state_text = "back ONLINE" if result["status"] == "online" else "DOWN"

    response_time_text = (
        f"{result['response_time']:.2f}s" if result["response_time"] is not None else "N/A"
    )

    message = {
        "content": (
            f"{emoji} **{website_url}** is {state_text}\n"
            f"Status: {result['detail']}\n"
            f"Response time: {response_time_text}\n"
            f"Time (UTC): {timestamp}"
        )
    }

    try:
        response = requests.post(webhook_url, json=message, timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
    except requests.exceptions.RequestException as exc:
        print(f"Error: failed to send Discord alert: {exc}", file=sys.stderr)


def main() -> int:
    website_url = os.environ.get("WEBSITE_URL")
    webhook_url = os.environ.get("DISCORD_WEBHOOK_URL")

    if not website_url:
        print("Error: WEBSITE_URL environment variable is not set.", file=sys.stderr)
        return 1
    if not webhook_url:
        print("Error: DISCORD_WEBHOOK_URL environment variable is not set.", file=sys.stderr)
        return 1

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    result = check_website(website_url)
    previous_status = load_previous_status(STATUS_FILE)

    print(f"[{timestamp}] {website_url} -> {result['status']} ({result['detail']})")

    # Only alert when the status differs from the last known status
    # (including the very first run, where "down" is worth announcing
    # but a first-run "online" is not treated as a change).
    if previous_status is not None and previous_status != result["status"]:
        send_discord_alert(webhook_url, website_url, result, timestamp)
    elif previous_status is None and result["status"] == "down":
        # First run and the site is already down - still worth alerting.
        send_discord_alert(webhook_url, website_url, result, timestamp)

    save_status(STATUS_FILE, result["status"], timestamp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
