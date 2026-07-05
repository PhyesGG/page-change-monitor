#!/usr/bin/env python3
"""Monitors a public web page and notifies a Discord webhook when its
content changes. Check interval configurable via the environment."""

import hashlib
import json
import logging
import os
import sys
import time
import urllib.error
import urllib.request
import urllib.robotparser
from urllib.parse import urlparse

USER_AGENT = "Mozilla/5.0 (compatible; PageWatcherBot/1.0; +page-change-monitor)"
REQUEST_TIMEOUT_SECONDS = 15
MIN_INTERVAL_SECONDS = 10  # avoids aggressive polling on a misconfiguration

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger("monitor")


class ConfigError(RuntimeError):
    pass


def load_config():
    target_url = os.environ.get("TARGET_URL", "").strip()
    webhook_url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not target_url:
        raise ConfigError("Missing TARGET_URL (URL of the page to monitor).")
    if not webhook_url:
        raise ConfigError("Missing DISCORD_WEBHOOK_URL (target Discord webhook).")

    interval_raw = os.environ.get("CHECK_INTERVAL_SECONDS", "300")
    try:
        interval = int(interval_raw)
    except ValueError:
        raise ConfigError(
            f"Invalid CHECK_INTERVAL_SECONDS: {interval_raw!r} (expected an integer)."
        )
    if interval < MIN_INTERVAL_SECONDS:
        raise ConfigError(
            f"CHECK_INTERVAL_SECONDS too low ({interval}s) — minimum {MIN_INTERVAL_SECONDS}s."
        )

    return {
        "target_url": target_url,
        "webhook_url": webhook_url,
        "interval": interval,
    }


def check_robots_allowed(target_url):
    """Checks the target site's robots.txt if it publishes one. If there is
    no robots.txt (or it is unreachable), access is considered allowed."""
    parsed = urlparse(target_url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    parser = urllib.robotparser.RobotFileParser()
    parser.set_url(robots_url)
    try:
        parser.read()
    except (urllib.error.URLError, OSError) as exc:
        log.warning("robots.txt unreachable (%s) — proceeding without known restrictions.", exc)
        return
    if not parser.can_fetch(USER_AGENT, target_url):
        raise ConfigError(
            f"{parsed.netloc}'s robots.txt disallows access to this page for this bot."
        )


def fetch_page(target_url):
    request = urllib.request.Request(target_url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
        return response.read()


def compute_hash(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def send_discord_notification(webhook_url: str, message: str) -> None:
    payload = json.dumps({"content": message}).encode("utf-8")
    request = urllib.request.Request(
        webhook_url,
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            log.info("Discord notification sent (status %s).", response.status)
    except urllib.error.HTTPError as exc:
        log.error("Discord webhook returned an HTTP error %s: %s", exc.code, exc.reason)
    except urllib.error.URLError as exc:
        log.error("Could not reach the Discord webhook: %s", exc.reason)


def run(config):
    check_robots_allowed(config["target_url"])
    last_hash = None
    log.info("Monitoring %s every %ss.", config["target_url"], config["interval"])
    while True:
        try:
            content = fetch_page(config["target_url"])
            current_hash = compute_hash(content)
        except urllib.error.HTTPError as exc:
            log.error("HTTP error %s while fetching the page: %s", exc.code, exc.reason)
        except urllib.error.URLError as exc:
            log.error("Page unreachable (%s) — retrying next cycle.", exc.reason)
        except TimeoutError:
            log.error("Timeout while fetching the page — retrying next cycle.")
        else:
            if last_hash is None:
                log.info("Initial fingerprint recorded (%s).", current_hash[:12])
            elif current_hash != last_hash:
                log.info("Change detected on %s.", config["target_url"])
                send_discord_notification(
                    config["webhook_url"],
                    f"Change detected on the monitored page: {config['target_url']}",
                )
            last_hash = current_hash

        time.sleep(config["interval"])


def main():
    try:
        config = load_config()
        run(config)
    except ConfigError as exc:
        log.error("Invalid configuration: %s", exc)
        sys.exit(1)
    except KeyboardInterrupt:
        log.info("Stop requested, exiting.")
        sys.exit(0)


if __name__ == "__main__":
    main()
