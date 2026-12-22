# osint-suite

A personal OSINT / recon monorepo of independent tools that used to be separate
repos, folded together for one place to find and run them.

> Authorized use only: your own accounts, consenting targets, CTFs, or
> engagements you have permission to run. Scraping and password cracking against
> third parties without consent may be illegal where you are.

## Layout

```
osint-suite/
├── CLAUDE.md            # you are here: lay of the land + usage
├── pyproject.toml       # shared Poetry env (Python tools only)
├── .gitignore
├── pw-cracker/          # Python  – offline hash cracker (rockyou-style)
│   ├── crack.py
│   └── README.md
├── scrapers/            # Chrome extensions (JavaScript, Manifest V3)
│   ├── instagram/       #   – scrape a profile's followers + following
│   └── facebook/        #   – scrape a profile's photo album + comments
├── dehashed/            # Python  – DeHashed v2 breach-search API client
│   ├── dehashed.py
│   └── README.md
├── email-forge/         # Python  – name + domain → candidate emails (stdlib)
├── wordlist-forge/      # Python  – seeds → mutated password wordlist (stdlib)
├── gravatar/            # Python  – email → avatar + public profile
├── phone-intel/         # Python  – phone → carrier / region / line-type
├── ip-intel/            # Python  – IP → geo + ASN (ip-api.com)
├── dossier/             # Python  – case file → report + graph + timeline
├── username-enum/       # Python  – username → which sites have that account
├── gh-user/             # Python  – GitHub username → profile + leaked commit emails
├── email-accounts/      # Python  – email → sites it's registered on (wraps holehe)
├── domain-intel/        # Python  – domain → RDAP + crt.sh subdomains + A records
├── exif/                # Python  – image → EXIF GPS / camera / timestamps (Pillow)
├── reverse-image/       # Python  – image → reverse-image matches (Playwright/Yandex)
├── google_lens/         # Python  – image → Google Lens results via r.jina.ai (stdlib)
└── spiderfoot/          # Python  – full OSINT automation suite (vendored 3rd-party)
```

## What's Python and what isn't (read this before the Poetry section)

Most are Python, and they do NOT all share dependencies:

| Module               | Stack                    | Runs via                          |
| -------------------- | ------------------------ | --------------------------------- |
| `pw-cracker`         | Python (stdlib + bcrypt) | the shared Poetry env below       |
| `dehashed`           | Python (requests+dotenv) | the shared Poetry env below       |
| `email-forge`        | Python (stdlib)          | the shared Poetry env below       |
| `wordlist-forge`     | Python (stdlib)          | the shared Poetry env below       |
| `gravatar`           | Python (stdlib+requests) | the shared Poetry env below       |
| `phone-intel`        | Python (phonenumbers)    | the shared Poetry env below       |
| `ip-intel`           | Python (requests)        | the shared Poetry env below       |
| `dossier`            | Python (networkx)        | the shared Poetry env below       |
| `username-enum`      | Python (requests)        | the shared Poetry env below       |
| `gh-user`            | Python (requests)        | the shared Poetry env below       |
| `email-accounts`     | Python (wraps `holehe`)  | the shared Poetry env below       |
| `domain-intel`       | Python (requests)        | the shared Poetry env below       |
| `exif`               | Python (Pillow)          | the shared Poetry env below       |
| `reverse-image`      | Python (Playwright)      | the shared Poetry env below (+ `playwright install chromium`) |
| `google_lens`        | Python (stdlib)          | the shared Poetry env below       |
| `scrapers/instagram` | JS Chrome extension      | loaded unpacked in Chrome         |
| `scrapers/facebook`  | JS Chrome extension      | loaded unpacked in Chrome         |
| `spiderfoot`         | Python, own pinned deps  | its own isolated venv (see below) |

So the "shared environment" owns `pw-cracker`, `dehashed`, the recon helpers
(`email-forge`, `wordlist-forge`, `gravatar`, `phone-intel`, `ip-intel`,
`dossier`), the identity/infra pivots (`username-enum`, `gh-user`,
`email-accounts`, `domain-intel`, `exif`), `reverse-image` (needs a one-time
`poetry run playwright install chromium`), and `google_lens` (stdlib only). The extensions have no Python. SpiderFoot ships ~25 old pinned dependencies
(`cryptography<4`, `pyOpenSSL<22`, `PyPDF2<2`, `networkx<2.7`, ...) plus its own
`requirements.txt` and `.git`; merging those into the shared env would drag
everything backwards, so it stays isolated on purpose.

## Shared Poetry environment

One virtualenv for the Python tools we own. `package-mode = false`, so Poetry
just manages the env; nothing is built or installed as a package.

```bash
cd M:\my_files\my_programs\osint-suite
poetry install                 # creates the venv, installs deps (bcrypt, requests, python-dotenv, phonenumbers, networkx, pillow, holehe, playwright)
poetry run python pw-cracker/crack.py <hash>
```

Add a Python dependency for a tool we own: `poetry add <pkg>`.

## Usage per module

### pw-cracker  (Python)
Offline hash cracker: md5/sha1/sha256/sha512 (unsalted + simple-salted),
bcrypt, and Django pbkdf2_sha256. Full detail in `pw-cracker/README.md`.

```bash
poetry run python pw-cracker/crack.py <hash>
poetry run python pw-cracker/crack.py --batch pw-cracker/hashes.txt
```

### scrapers/instagram  (Chrome extension)
Scrapes a target profile's followers and following (handle, name, profile pic)
into `Downloads/ig-scrape-<handle>/`. See `scrapers/instagram/guide.md`.

1. `chrome://extensions` → enable **Developer mode** → **Load unpacked** →
   select `scrapers/instagram`.
2. Log into Instagram, open the target profile.
3. Click the extension icon, enter the handle, click scrape.

### scrapers/facebook  (Chrome extension)
Walks a profile's photo lightbox, scraping image + caption + location + poster +
date + visible comments into per-photo folders under Downloads. See
`scrapers/facebook/README.md`.

1. `chrome://extensions` → **Developer mode** → **Load unpacked** →
   select `scrapers/facebook`.
2. Log into Facebook, open the target's **Photos** tab, click a photo to open
   the lightbox.
3. Click the extension icon, set folder / max photos / delay, **Start scraping**.

### dehashed  (Python)
DeHashed v2 API client: search breach data by email / domain / username / etc.
and save JSON + CSV to `dehashed/results/`. API key lives in `dehashed/.env`
(git-ignored). Full detail in `dehashed/README.md`.

```bash
poetry run python dehashed/dehashed.py --type email --value foo@bar.com
poetry run python dehashed/dehashed.py --selftest      # offline mock, no credits
```

### recon helpers  (Python, shared env)
Six small single-purpose tools, each with its own `README.md` and a `--selftest`
offline self-check. All free; only `gravatar --fetch` and `ip-intel` hit the
network.

```bash
poetry run python email-forge/forge.py    --name "John Doe" --domain example.com  # name+domain → candidate emails
poetry run python wordlist-forge/forge.py fluffy summer --suffix 0804 -o wl.txt    # seeds → mutated wordlist
poetry run python gravatar/gravatar.py    --email foo@bar.com --fetch              # email → avatar + profile
poetry run python phone-intel/phone.py    --number "+14155552671"                 # phone → carrier/region/type
poetry run python ip-intel/ip.py          --ip 8.8.8.8                            # IP → geo + ASN
poetry run python dossier/dossier.py      --case investigations/x.json --out investigations/x_dossier  # case → report+graph+timeline
```

`dossier` consumes a JSON case file (`{"target", "facts":[{type,value,source,confidence,date}]}`)
and writes `report.md`, `timeline.md`, `graph.graphml`. See `dossier/README.md`.

### identity & infra pivots  (Python, shared env)
Five more single-purpose tools, each with its own `README.md` and a `--selftest`
offline check. All free. Every one hits the network except on `--selftest`;
`exif` needs Pillow and `email-accounts` wraps `holehe` (both pulled by `poetry
install`). Live-tested 2026-11.

```bash
poetry run python username-enum/username_enum.py <handle>      # username → accounts across 13 vetted sites
poetry run python gh-user/gh.py <github-user>                  # GitHub user → profile + commit-author emails
poetry run python email-accounts/accounts.py <email>           # email → sites it's registered on (wraps holehe)
poetry run python domain-intel/domain.py <domain>              # domain → RDAP + crt.sh subdomains + A records
poetry run python exif/exif_read.py <image...>                 # image → EXIF GPS / camera / timestamps
```

### google_lens  (Python, shared env)

Stdlib-only image reverse-search through Google Lens by way of `r.jina.ai`. Direct
Lens is IP-blocked from this machine; the reader route works but is rate-limited
(most attempts return HTTP 429, roughly one success every several minutes). Results
are lookalike "visual matches", not identifications. Local images are uploaded to a
public host (Catbox by default; Imgur needs `IMGUR_CLIENT_ID`) before Lens fetches
them. See `google_lens/README.md`.

```bash
poetry run python google_lens/lens.py <image.jpg>             # upload + Lens search
poetry run python google_lens/lens.py <image-url>              # Lens search from a public URL
poetry run python google_lens/lens.py <image.jpg> --retries 10 --delay 25 --json out.json
poetry run python google_lens/lens.py --selftest               # offline parser check
```

### spiderfoot  (Python, isolated)
Vendored SpiderFoot 4.0: 200+ modules, CLI-only (web UI stripped out). Do NOT install it into the
shared env; give it its own isolated venv (its old pinned deps stay contained):

```bash
cd spiderfoot
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt
python sf.py -M                                 # list available modules
python sf.py -s example.com -u footprint -o csv # scan by use-case, CSV to stdout
```

## Notes

- **Git**: single git repo on `main`, SpiderFoot fully vendored (its internal
  `.git` was removed). No remote configured yet; add one at the top level when
  ready.
- **pw-cracker data** (`rockyou.txt`, `hashes*.txt`, cracked output) is
  git-ignored: large and/or sensitive. See `.gitignore`.
- **Secrets**: `dehashed/.env` (your DeHashed API key) and `dehashed/results/`
  (pulled breach data) are git-ignored. Never commit them.
