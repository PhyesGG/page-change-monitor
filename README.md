# Page Watcher → Discord

Monitors a public web page and sends a notification to a Discord channel
as soon as the page's content changes. Check interval is configurable.

## Installation

```
pip install -r requirements.txt   # no third-party dependency (Python 3.11)
```

## Configuration

Copy `.env.example` to `.env` and fill in:

- `TARGET_URL` — URL of the public page to monitor.
- `DISCORD_WEBHOOK_URL` — URL of the Discord webhook that will receive the
  alert. To get it: Discord > Channel Settings > Integrations > Webhooks
  > Create Webhook > Copy Webhook URL.
- `CHECK_INTERVAL_SECONDS` — delay between two checks, in seconds
  (300 by default, minimum 10).

Load these variables into the environment before running the script,
for example:

```
export $(grep -v '^#' .env | xargs)
```

## Usage

```
python3 monitor.py
```

Example output:

```
2026-07-02 09:50:12 [INFO] Monitoring https://example.com/page-to-monitor every 300s.
2026-07-02 09:50:12 [INFO] Initial fingerprint recorded (a94a8fe5ac66).
2026-07-02 09:55:12 [INFO] Change detected on https://example.com/page-to-monitor.
2026-07-02 09:55:12 [INFO] Discord notification sent (status 204).
```

The script runs continuously (`Ctrl+C` to stop). On the first cycle it
records the page's fingerprint without notifying; changes are only
reported from the second cycle onward.

## Known limitations

- Detects a change in the raw content of the page (SHA-256 fingerprint
  of the downloaded HTML). Does not target a specific area of the page:
  any modification to the HTML (including dynamic elements like a
  visitor counter) triggers a notification.
- Respects the target site's `robots.txt` if it publishes one; the
  script refuses to start if access is disallowed for its user agent.
- Handles only one webhook and one page per instance. To monitor
  several pages, run several instances with different environment
  variables.
