# Tests — Page Watcher → Discord

All tests below were actually executed (no theoretical simulation). No
real secret is used: the Discord webhook is replaced by a local HTTP
receiver that verifies the JSON payload received, since no test Discord
webhook was available in this environment.

## 1. Configuration validation (`load_config`)

Command:

```
python3 -c "
import importlib.util
spec = importlib.util.spec_from_file_location('monitor', 'monitor.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
import os
os.environ.pop('TARGET_URL', None)
os.environ.pop('DISCORD_WEBHOOK_URL', None)
try:
    m.load_config()
    print('FAIL: no exception raised')
except m.ConfigError as e:
    print('OK config error (missing TARGET_URL):', e)
os.environ['TARGET_URL'] = 'https://example.com'
os.environ['DISCORD_WEBHOOK_URL'] = 'https://discord.com/api/webhooks/x/y'
os.environ['CHECK_INTERVAL_SECONDS'] = '3'
try:
    m.load_config()
    print('FAIL: no exception raised')
except m.ConfigError as e:
    print('OK config error (interval too low):', e)
os.environ['CHECK_INTERVAL_SECONDS'] = '60'
print('OK valid config:', m.load_config())
"
```

Actual output obtained:

```
OK config error (missing TARGET_URL): Missing TARGET_URL (URL of the page to monitor).
OK config error (interval too low): CHECK_INTERVAL_SECONDS too low (3s) — minimum 10s.
OK valid config: {'target_url': 'https://example.com', 'webhook_url': 'https://discord.com/api/webhooks/x/y', 'interval': 60}
```

## 2. robots.txt + real fetch on a public page

Command:

```
python3 -c "
import importlib.util
spec = importlib.util.spec_from_file_location('monitor', 'monitor.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
m.check_robots_allowed('https://example.com/')
print('OK robots.txt example.com: access allowed, no exception')
content = m.fetch_page('https://example.com/')
h = m.compute_hash(content)
print('OK real fetch_page, size=%d bytes, hash=%s' % (len(content), h[:16]))
"
```

Actual output obtained:

```
OK robots.txt example.com: access allowed, no exception
OK real fetch_page, size=559 bytes, hash=ff67a9d764d6a236
```

## 3. Full run: change detection + real webhook delivery

Setup: a local HTTP server (`python3 -m http.server`) serves a static
page that gets edited mid-run, and a local webhook receiver (Python
script using `http.server`) records the JSON payload of every POST
received. `monitor.py` is launched as a real process, with no mock of
the code under test.

Exact commands executed:

```
python3 -m http.server 8900 --directory /tmp/pagewatch_test &
python3 /tmp/pagewatch_test/webhook_receiver.py &

export TARGET_URL="http://127.0.0.1:8900/page.html"
export DISCORD_WEBHOOK_URL="http://127.0.0.1:8901/"
export CHECK_INTERVAL_SECONDS="10"
timeout 25 python3 /root/orders/DEMO-003/draft/monitor.py > monitor_run.log 2>&1 &

sleep 12
echo "<html><body>version 2 - changed</body></html>" > /tmp/pagewatch_test/page.html
```

Actual script output (`monitor_run.log`):

```
2026-07-02 20:36:25,317 [INFO] Monitoring http://127.0.0.1:8900/page.html every 10s.
2026-07-02 20:36:25,318 [INFO] Initial fingerprint recorded (1235a413b76e).
2026-07-02 20:36:45,322 [INFO] Change detected on http://127.0.0.1:8900/page.html.
2026-07-02 20:36:45,323 [INFO] Discord notification sent (status 204).
```

JSON payload actually received by the webhook (`received.log`):

```
{"content": "Change detected on the monitored page: http://127.0.0.1:8900/page.html"}
```

Confirms: change detected on the correct cycle, no false alert on the
initial cycle, real HTTP POST sent with the correct `Content-Type` and
JSON body, all client-facing text in English.

## Test limitations

- The real Discord webhook was not tested (no test webhook available in
  this environment) — replaced by a local HTTP receiver that validates
  the JSON payload sent (same format expected by the Discord webhook
  API).
- Load / long-duration testing was not performed (the script runs in an
  infinite loop by design; tested over two full cycles only).
