# Website Uptime Monitor

A small Python bot that checks whether a website is reachable and posts an
alert to Discord whenever the site's status changes (online → down or
down → online). Designed to run on a schedule via GitHub Actions, but works
just as well run locally or from cron.

## How it works

- Reads the website to monitor from the `WEBSITE_URL` environment variable.
- Sends an HTTP GET request with a 10 second timeout.
  - HTTP status codes **200–399** are treated as **online**.
  - HTTP status codes **400+**, connection errors, and timeouts are treated
    as **down**.
- Remembers the last known status in `status.json`.
- Only posts to Discord when the status **changes** from the last run (so
  you don't get spammed every 30 minutes while the site is healthy).
- The Discord webhook URL is read from `DISCORD_WEBHOOK_URL` and is never
  hardcoded anywhere in the code.

## Files

| File | Purpose |
|---|---|
| `uptime_monitor.py` | The monitor script: checks the site, compares against the last known status, and sends a Discord alert on change. |
| `requirements.txt` | Python dependencies (`requests`, `python-dotenv`). |
| `.gitignore` | Excludes secrets and generated/local files (`.env`, `status.json`, `__pycache__/`, `.venv/`) from version control. |
| `.env.example` | Template showing which environment variables to set. Copy to `.env` and fill in real values — `.env` itself is never committed. |
| `status.json` | Auto-generated at runtime to remember the last known status. Not committed to git. |
| `.github/workflows/uptime-monitor.yml` | GitHub Actions workflow that runs the monitor every 30 minutes. |

## 1. Install the required packages

It's recommended to use a virtual environment:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

(On macOS/Linux, activate with `source .venv/bin/activate` instead.)

## 2. Create your `.env` file

Copy the example file and fill in your real values:

```bash
copy .env.example .env
```

(On macOS/Linux: `cp .env.example .env`)

Then edit `.env`:

```
WEBSITE_URL=https://example.com
DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/xxxxxxxx/xxxxxxxx
```

To get a Discord webhook URL: in Discord, go to **Server Settings →
Integrations → Webhooks → New Webhook**, pick a channel, and copy the
webhook URL.

`.env` is listed in `.gitignore` and will never be committed.

## 3. Run the bot locally

```bash
python uptime_monitor.py
```

The script loads `.env` automatically (via `python-dotenv`) if it's present.
Each run prints the current status to the console, e.g.:

```
[2026-07-26 20:15:00 UTC] https://example.com -> online (HTTP 200)
```

The first time it detects the site is down, or any time the status flips
between runs, it will also post an alert to your Discord channel.

## 4. Test that Discord alerts work

Since alerts only fire on a status **change**, you need to force a change
between two runs to see it in action:

1. Run the script once against a working site (e.g. `https://example.com`)
   to establish an initial "online" status in `status.json`.
2. Temporarily set `WEBSITE_URL` to something that will fail — an
   unreachable host (e.g. `https://this-domain-does-not-exist-12345.com`) or
   a URL that returns a 404 — and run the script again. You should see a
   🔴 alert in Discord.
3. Set `WEBSITE_URL` back to the working site and run again. You should see
   a 🟢 "back online" alert.

You can also delete `status.json` to reset the monitor's memory and force
it to treat the next run as a fresh check.

## 5. Configure GitHub Actions to run every 30 minutes

The workflow at `.github/workflows/uptime-monitor.yml` is already set up
with a cron schedule (`*/30 * * * *`) and a manual `workflow_dispatch`
trigger for testing.

To enable it on GitHub:

1. Push this repository to GitHub (the `.github/workflows` folder must be
   included).
2. In your GitHub repo, go to **Settings → Secrets and variables →
   Actions → New repository secret** and add:
   - `WEBSITE_URL` — the site you want to monitor
   - `DISCORD_WEBHOOK_URL` — your Discord webhook URL
3. That's it — GitHub Actions will run the monitor every 30 minutes
   automatically. Because `status.json` is gitignored (not committed),
   the workflow uses the GitHub Actions cache to persist the last known
   status between scheduled runs.
4. To test immediately without waiting for the schedule, go to the
   **Actions** tab, select **Website Uptime Monitor**, and click
   **Run workflow** to trigger it manually.

Note: GitHub Actions scheduled workflows run on GitHub's own schedule and
may be delayed slightly (typically a few minutes) during periods of high
platform load — this is normal and not a bug in the monitor.
