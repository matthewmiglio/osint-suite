# google_lens

Google Lens by-URL through the `r.jina.ai` reader. Stdlib only; runs in the shared
Poetry env or with plain `python`.

> Authorized use only: your own images, consenting subjects, CTFs, or engagements you
> have permission to run. The tool uploads a local image to a public host so Google Lens
> can fetch it. It does not bypass a login or a payment. Only upload images you have
> the right to publish, and do not use the results to identify people without consent.

## Why this exists

Direct `lens.google.com/uploadbyurl` requests from this machine are blocked with
`google.com/sorry/index` ("unusual traffic"). Fetching the same Lens page through
`r.jina.ai` works, but it is rate-limited: most attempts return HTTP 429, and roughly
one request succeeds every several minutes. The results are "visual matches", which are
lookalike clusters, not identifications. Exact matches are rare.

## Usage

```bash
cd M:/my_files/my_programs/osint-suite

# Local image: upload to a public host, then query Lens.
python google_lens/lens.py path/to/image.jpg

# Already-public image URL: skip the upload.
python google_lens/lens.py https://example.com/image.jpg

# Save the parsed result and the raw Lens markdown.
python google_lens/lens.py path/to/image.jpg --json out.json --save-body lens.md

# Retry harder / wait longer when Google is returning 429.
python google_lens/lens.py path/to/image.jpg --retries 10 --delay 25

# Offline parser self-check.
python google_lens/lens.py --selftest
```

Exit codes:

- `0`: a Lens page was read (HTTP 200 and not rate-limited).
- `1`: upload failed, or an output file could not be written.
- `2`: the Lens fetch failed (`rate_limited`, `no_image`, `http_error`,
  `server_error`, `network_error`), or the command line was invalid.

`--retries` must be at least 1, `--delay` at least 0, and `--timeout` greater than 0.

## Upload hosts

- **catbox** (default first choice): no account, no API key.
- **imgur**: anonymous upload needs a Client-ID. Pass `--imgur-client-id` or set
  `IMGUR_CLIENT_ID`. With `--host auto`, Imgur is skipped when no Client-ID is set;
  with `--host imgur`, a missing Client-ID is an error.
- `--host auto` tries Catbox, then Imgur. `--host catbox` or `--host imgur` forces one.

Uploading sends the image to a third-party host (Catbox or Imgur) where it is public.
The tool sends only a generic name such as `image.jpg` (never your local file name), but
the image bytes and extension are sent. Images are not deleted by this tool after the
search, so treat an upload as public and persistent, check the host's terms of service,
and use it only for images you are allowed to publish. If the image is already public,
pass its URL instead of uploading it. The image URL is also sent to `r.jina.ai` and
Google Lens.

## Output

JSON with the query image, upload host, HTTP status, attempt count, `about_results`
count, exact/visual tab URLs, and a `results` list of `{title, goto_url}` entries (in
page order, deduplicated by target URL, so two results with the same title are both
kept). The `goto_url` values are Google redirect links; resolve them only if you need
the target. On failure the JSON includes `ok: false`, a `reason`, and `error` when the
request itself failed. `--save-body` still writes the response body (for example a
rate-limit page) when one was received.

## Limits

- Rate-limited. Use `--delay 15-25` and a retry loop. HTTP 429, 5xx, and network
  errors are retried; other 4xx responses fail immediately. Rate-limit detection also
  looks for Google's `sorry/index` / `unusual traffic` page and Jina rate-limit text.
- Results are visual matches (lookalikes), not confirmed identities. A pixel match is
  required before calling something a source.
- The exact-matches tab may be unreadable when the request is throttled.
- `r.jina.ai` has its own shared rate limit (about 20 requests per 60 seconds per IP
  for keyless use). Parallel agents will contend for it.

## Files

- `lens.py` - upload, fetch, parse, CLI.
- `README.md` - this file.
