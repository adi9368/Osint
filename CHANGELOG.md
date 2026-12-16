# CHANGELOG

## v2.0.0 fixes (post-release)
- deep_dive exceeded the chat tool timeout (192s) → killed → "no scan": cap raised to 260s, dive trimmed to 1 variant, skipped when >25 hosts blocked
- answer stream capped at 30s so a dead model can't hang a turn
- sweep concurrency 120 → 40 with connect-error retry + jitter: mass "blocked" was local socket exhaustion, not the sites

## v2.0.0
- **artifact graph**: `nodes` / `edges` / `evidence` tables, confidence + provenance on every link
- **pivot engine** (`frontier.py`): budgeted recursive expansion across handle → email → domain → ip
- **cases**: investigations grouping nodes + scans, active-case attach
- **watchlist**: scheduled re-runs with notifications on new nodes
- **plugin SDK**: `plugins/*.py` with MANIFEST + RUN, listed in UI, runnable via API
- **users + audit log**: roles (admin/operator), login/case/scan events recorded
- **proxy pool**: `proxy_url` egress + `/api/proxies/test` (http proxy + tor)
- **tests**: graph/frontier/ingest/totp
- UI: Graph, Cases, Watchlist, Plugins views

## v1.5.1
- github email check: signup_check endpoint is dead (404 for every address) → now uses the **search API with a free PAT** (`github_token` in settings); without a token it reports `unknown` instead of a wrong answer
- LLM: **3 attempts with backoff** before giving up
- local dossier (used when the model is unreachable) now lists **registered accounts**, identity fields, blocked list and reads — it no longer says "nothing confirmed" when office365/firefox are registered

## v1.5.0
- **auto-recon chain** (`/api/auto-recon`, agent tool `auto_recon`): email → derived handles → 520-platform sweep → domain → A record → ip intel, depth-capped at 4 steps so it can't explode
- **profile meta**: instagram / tiktok / github / telegram confirmed hits now carry creation date, followers, bio where public; persisted to a new `findings` table
- **PDF dossier** (`/api/report/pdf?scan=id`): fpdf2, black + violet cover, exec summary, per-block tables
- **ghost mode**: rotating UA pool (10 browsers) + jitter delay 0.12–0.45s per request, toggle in settings. deliberately *not* 1s — that would make a 520-site sweep take 9 minutes
- **dashboard**: api key status dots, active proxy/tor indicator, bigger agent/nuclear buttons
- **proxy support**: optional `proxy_url` for clearnet scans
- findings table + index in sqlite
- version string → 1.5.0

## v1.2.0
- 420 → 520 username platforms
- email recon 17 → 21 providers (mail.ru, proton, snapchat, venmo)
- false-positive tightening on snapchat/venmo
- ip providers parallelised (82s → 12s), sweep 56s → 15s
- sources merged instead of exclusive
- local dossier when the model is unreachable
- optional 2FA (TOTP), `local.json` key store excluded from zip

## v1.0.0
- first release: agent, nuclear, 404 platforms, leaks, darkweb, image, geo, patterns
