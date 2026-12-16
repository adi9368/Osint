# SHADOW OSINT v2.0.0

operator console for open-source intelligence.
nuclear sweeps · autonomous agent · 404 platforms · leak databases · dark web through tor · social content + comments · face/reverse image search · pattern engine · dark map geolocation.

created by 𝙎𝙃ΔDØW VØRTΞX · @officiall_Blackhat

---

## v1.5.0 changelog
- **auto-recon chain** — email → handle → 520 sweep → domain → ip, one endpoint, depth capped
- **profile meta** — creation date, followers, bio stored per confirmed account (`findings` table)
- **PDF dossier** — `/api/report/pdf?scan=id`, black + violet, cover + summary + tables
- **ghost mode** — rotating UA (10 browsers) + 0.12–0.45s jitter, toggle in settings
- **dashboard** — api key status dots, proxy/tor indicator, larger mode buttons
- optional `proxy_url` egress

## v1.2.0 changelog
- username sweep: **420 → 520 platforms** (art, dev, gaming, CN/JP/KR, shopping, fitness, crypto, blogs)
- email: **+4 registration checks** (mail.ru, proton, snapchat, venmo) → 21 providers total
- sources now run **together**: serpapi + free engines merged, apify + public profile in one sweep
- ip scan: 9 providers **in parallel** → 82s → 12s
- username fast sweep: 56s → 15s (5s per host, no double retry)
- dossier + pivots in **parallel**, local dossier when the model is unreachable
- geo: photo → exif gps → pin, else ai read → place → pin
- per-engine image buttons pull live (yandex/serpapi/saucenao)
- optional **2FA** (TOTP), local-only `local.json` for keys, excluded from the zip

---

## run

```bash
chmod +x run.sh
./run.sh
# http://127.0.0.1:1337
```

windows: double-click `run.bat`.

first boot asks one thing: **what should we call you?** no password, no recovery code.
change the name anytime in settings → session. `reset instance` is there too, behind a typed `WIPE`.

---

## what's inside

| layer | what |
|---|---|
| **agent** | a real chat: greets, asks, remembers, calls tools only when you ask, summarises and asks the next question |
| **nuclear** | every applicable module at once |
| **username** | **520 platforms**, api checks on the big ones, profile meta extraction |
| **email** | mx, deliverability, gravatar, leaks, breaches, open-web |
| **phone** | country, carrier, live whatsapp/telegram checks, leaks |
| **domain** | dns, rdap, cert transparency, wayback |
| **ip** | geo, asn, rdns, rdap, reputation |
| **image** | url **or file**, uploads to yandex/bing/lens/saucenao, hashes, ai vision, **thumbnail grid of real matches** |
| **leaks** | ahmia onion index (5 passes), providers, executed site: searches |
| **darkweb** | ahmia + duckduckgo onion + torch + intelx |
| **social** | posts, reels, videos and **comment threads** |
| **whatsapp** | registration + chat link + your own api |
| **crypto** | btc / eth wallet |
| **geo** | dark map, exif gps from photos |
| **web** | real searches, pdf / github / paste passes |
| **discord** | id → profile with your bot token |

---

## the pattern engine

no ai needed. every sweep gets deterministic cross-checks:

- handle reused across 25+ platforms → generic, not unique
- email local part == a confirmed handle → same person
- disposable / role / free provider flags
- proxy or hosting ip → not a real location
- domain registered under a year → fresh infrastructure
- leak provider record counts
- repeated onion hosts → mirrors / seo junk

result order: **key findings → patterns → confirmed accounts → content → infra → dorks**.

---

## third-party apis

settings → **Third-party APIs**. paste any endpoint for telegram / instagram / facebook / tiktok / whatsapp / custom, using `{q}` and `{key}` placeholders. the agent calls them automatically and flattens the json into findings.

```
https://my-api.com/tg?u={q}&k={key}
```

---

## ai

settings → AI / LLM → preset → key → save.

16 presets: opencode zen · opencode · deepseek · openai · openrouter · groq · cerebras · mistral · together · fireworks · deepinfra · xai · moonshot · nvidia · ollama · lm studio.

shipped pointer: **OpenCode Go** `opencode.ai/zen/go/v1` + `deepseek-v4.1-flash`.
the go gateway needs an `x-opencode-session` header — the client adds it automatically.

unlocks: agent planner, dossier, ranked pivots, image vision, analyst chat.

---

## leaks / darkweb

```bash
tor &
```

ahmia's search is tor-only and rotates its anti-bot token — handled automatically.
without keys you still get the onion leak index + executed clearnet searches.

---

## files

```
run.sh / run.bat   boot
server.py          routes · sessions · jobs · stats · agent
core.py            sqlite · scrypt auth · recovery · config schema · presets
collectors.py      every module + nuclear + agent + patterns
brain.py           llm: plan · dossier · pivots · vision
report.py          md / json
data.py            404 platform armory + dorks
web/               sidebar spa, pure black
KEYS.txt           every key, where to get it, how many you need
GUIDE.txt          operator manual
```

---

## minimum viable setup

1 ai key + 1 leak key + 1 social key = fully armed. three keys.

`𝙎𝙃ΔDØW VØRTΞX · @officiall_Blackhat`
