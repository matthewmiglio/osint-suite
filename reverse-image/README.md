# reverse-image  (Python, shared env + Playwright)

Upload a local image to a reverse-image engine and scrape who/what it matches.
The high-value OSINT use: a **face/tattoo match** is one of the strongest ties
between two profiles — it corroborates a link that a shared handle alone cannot.

Yandex only for now (best free engine for faces/people).

## Install
Playwright + its Chromium are part of the shared Poetry env:

```bash
poetry install
poetry run playwright install chromium   # one-time browser download
```

## Run
```bash
poetry run python reverse-image/revimg.py <image> [--headless] [--timeout 240] [--out shot.png]
```

Runs **headed by default** so you can solve Yandex's SmartCaptcha in the window;
the script waits for results to appear, then scrapes them. `--headless` skips the
window but a captcha will then just time out.

Outputs JSON: the engine's text guess, external result links (title + domain +
url), and a results screenshot (`--out`, default `reverse-image/_result.png`).

## Reading the output (important)
Result domains/names are **leads, not proof**. A visual match still has to clear
the investigate skill's **two-tie rule** before you treat two profiles as the same
person: a face match is a strong tie, but confirm with a second independent one
(shared email/phone, self-reference, etc.) before folding a cluster into the target.

### Yandex returns LOOKALIKES, not sources — eyeball every hit
Tested 2026-11 against a known AI-generated / burner face: both the **"Similar
images"** strip and the **"Sites"** list filled with *different* women who merely
resemble the query — influencer and cam-girl aggregators (reddnsfw, 4archive,
girlsofj, joyourself, livePrivates), plus a named-celebrity guess ("alexis ren").
**None were the query image.** Do not read these as "the photo exists at
`<domain>`."

Rules of thumb:
- **"Similar images" is always a lookalike row.** It says the face fits a visual
  cluster (e.g. young white female influencer), never that it found *that* person.
- **"Sites" / external links are also mostly lookalikes.** Open the thumbnail and
  compare it to your query pixel-for-pixel (same outfit, same background, same
  pose) before claiming a match. A different top or backdrop = different photo =
  not a hit.
- **Resolution/filename alone proves nothing.** A larger copy (e.g. 1080×1350) of
  a *visually similar* image is still a different image unless the content matches.
- **A real exact-source hit looks different:** the same photo at multiple sizes
  across several domains, identical composition. That is rare and worth chasing;
  a scattered crowd of near-matches is the normal, low-signal result.
- **Shared studio backdrops inflate false matches.** Rentable photo sets (the
  newspaper-wall "kiss me" backdrop, neon-sign walls) put many unrelated people in
  near-identical frames. Crop to the *face* before searching to cut that noise.
- For a burner self-audit, "a crowd of lookalikes, no exact copy" is a **pass**,
  not a finding. Only a confirmed pixel-match to a real, datable original is a hole.

## Limits
- Single engine, brittle CSS selectors (Yandex markup drifts), no retries.
  Upgrade path: add `--engine google|bing` or move to their APIs.
- Yandex anti-bot may captcha every run; that's why it's headed.
