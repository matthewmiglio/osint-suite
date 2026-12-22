#!/usr/bin/env python
"""Google Lens by-URL through the r.jina.ai reader.

Authorized use only: your own images, consenting subjects, CTFs, or engagements you
have permission to run. The tool uploads a local image to a public host so Google
Lens can fetch it, then reads the Lens results through r.jina.ai. It does not bypass
a login or a payment; it only uses public pages.

Uploaded images are public on the chosen host. Do not upload private or sensitive
images, and do not use the results to identify people without consent.

Usage:
    python google_lens/lens.py image.jpg
    python google_lens/lens.py https://example.com/image.jpg --json out.json
    python google_lens/lens.py image.jpg --host catbox --retries 8 --delay 20
    python google_lens/lens.py --selftest
"""

import argparse
import json
import mimetypes
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/156.0.0.0 Safari/537.36")
JINA_LENS = "https://r.jina.ai/https://lens.google.com/uploadbyurl?url="

VISUAL_RESULT_RE = re.compile(
    r"\[!\[Image \d+\]\([^)]*\)\s*([^\]]{3,200})\]"
    r"\((https?://www\.google\.com/goto\?url=[^)]+)\)")
PLAIN_GOTO_RE = re.compile(
    r"\[([^\]]{3,200})\]"
    r"\((https?://www\.google\.com/goto\?url=[^)]+)\)")
EXACT_TAB_RE = re.compile(
    r"\[Exact matches\]\((https?://(?:www\.)?google\.[a-z.]+/search\?[^)]*?\budm=48\b[^)]*)\)")
VISUAL_TAB_RE = re.compile(
    r"\[Visual matches\]\((https?://(?:www\.)?google\.[a-z.]+/search\?[^)]*?\budm=44\b[^)]*)\)")
ABOUT_RE = re.compile(r"About ([\d,]+) results?")

SELFTEST_MD = """# Google Lens

Search Results

[![Image 1](blob:https://www.google.com/abc) Example Site](https://www.google.com/goto?url=CAES_example)
[![Image 2](blob:https://www.google.com/def) Another Site](https://www.google.com/goto?url=CAES_example2)

[Exact matches](https://www.google.com/search?udm=48&lns_mode=un)
[Visual matches](https://www.google.com/search?udm=44&lns_mode=un)

About 60 results
"""

_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".avif", ".heic"}


def _encode_multipart(fields, files):
    boundary = "----WebKitFormBoundary" + uuid.uuid4().hex
    body = b""
    for key, value in fields.items():
        if "\r" in key or "\n" in key or '"' in key:
            raise ValueError(f"invalid multipart field name: {key!r}")
        body += (f"--{boundary}\r\n"
                 f'Content-Disposition: form-data; name="{key}"\r\n\r\n').encode("utf-8")
        body += str(value).encode("utf-8") + b"\r\n"
    for key, (filename, content, content_type) in files.items():
        if "\r" in key or "\n" in key or '"' in key:
            raise ValueError(f"invalid multipart field name: {key!r}")
        safe_name = filename.replace("\r", "").replace("\n", "").replace('"', "")
        if not safe_name:
            safe_name = "image.jpg"
        body += (f"--{boundary}\r\n"
                 f'Content-Disposition: form-data; name="{key}"; '
                 f'filename="{safe_name}"\r\n'
                 f"Content-Type: {content_type}\r\n\r\n").encode("utf-8")
        body += content + b"\r\n"
    body += (f"--{boundary}--\r\n").encode("ascii")
    return body, f"multipart/form-data; boundary={boundary}"


def _post_multipart(url, fields, files, timeout=90):
    body, content_type = _encode_multipart(fields, files)
    req = urllib.request.Request(url, data=body, headers={
        "Content-Type": content_type,
        "User-Agent": UA,
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _read_image(path):
    if not os.path.isfile(path):
        raise RuntimeError(f"not a readable file: {path}")
    with open(path, "rb") as fh:
        content = fh.read()
    if not content:
        raise RuntimeError(f"image file is empty: {path}")
    return content


def _upload_file_spec(path, content):
    """Build (filename, content_type) without leaking the local file name."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in _IMAGE_EXTS:
        ext = ".jpg"
    filename = "image" + ext
    content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    return filename, content_type


def upload_catbox(path):
    content = _read_image(path)
    filename, content_type = _upload_file_spec(path, content)
    raw = _post_multipart(
        "https://catbox.moe/user/api.php",
        {"reqtype": "fileupload"},
        {"fileToUpload": (filename, content, content_type)},
    )
    url = raw.decode("utf-8", "replace").strip()
    if not url.startswith("https://") and not url.startswith("http://"):
        raise RuntimeError(f"catbox returned unexpected response: {url[:200]}")
    return url


def upload_imgur(path, client_id):
    if not client_id:
        raise RuntimeError("Imgur requires IMGUR_CLIENT_ID or --imgur-client-id")
    content = _read_image(path)
    filename, content_type = _upload_file_spec(path, content)
    body, ctype = _encode_multipart({}, {"image": (filename, content, content_type)})
    req = urllib.request.Request(
        "https://api.imgur.com/3/image",
        data=body,
        headers={
            "Content-Type": ctype,
            "Authorization": f"Client-ID {client_id}",
            "User-Agent": UA,
        },
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        raw = resp.read().decode("utf-8", "replace")
    try:
        payload = json.loads(raw)
    except ValueError:
        raise RuntimeError(f"imgur returned non-JSON response: {raw[:200]!r}")
    if not isinstance(payload, dict) or not payload.get("success"):
        detail = payload.get("data", {}).get("error") if isinstance(payload, dict) else None
        raise RuntimeError(f"imgur upload failed: {detail or raw[:200]}")
    link = (payload.get("data") or {}).get("link")
    if not isinstance(link, str) or not link.startswith(("http://", "https://")):
        raise RuntimeError(f"imgur returned no image link: {raw[:200]}")
    return link


def upload_image(path, host="auto", imgur_client_id=None):
    """Upload a local image. Returns (url, host)."""
    client_id = imgur_client_id or os.environ.get("IMGUR_CLIENT_ID")
    if host == "catbox":
        return upload_catbox(path), "catbox"
    if host == "imgur":
        return upload_imgur(path, client_id), "imgur"
    if host != "auto":
        raise ValueError(f"unknown host: {host}")
    errors = []
    try:
        return upload_catbox(path), "catbox"
    except Exception as exc:
        errors.append(f"catbox: {exc}")
    if not client_id:
        errors.append("imgur: no Client-ID (set IMGUR_CLIENT_ID or --imgur-client-id)")
    else:
        try:
            return upload_imgur(path, client_id), "imgur"
        except Exception as exc:
            errors.append(f"imgur: {exc}")
    raise RuntimeError("; ".join(errors))


def _get(url, timeout=90):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "x-no-cache": "true",
        "Accept": "text/plain, text/markdown, */*",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", "replace"), None
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read().decode("utf-8", "replace")
        except Exception:
            body = ""
        finally:
            try:
                exc.close()
            except Exception:
                pass
        return exc.code, body, exc
    except Exception as exc:
        return None, "", exc


def _is_rate_limited(status, body):
    if status == 429:
        return True
    lowered = (body or "").lower()
    if "google.com/sorry/index" in lowered or "unusual traffic" in lowered:
        return True
    if len(lowered) < 4000 and ("rate limit" in lowered or "too many requests" in lowered):
        return True
    return False


def fetch_lens(image_url, retries=6, delay=18, timeout=90):
    """Fetch a Google Lens by-URL page through r.jina.ai. Returns a dict."""
    url = JINA_LENS + urllib.parse.quote(image_url, safe="")
    retries = max(1, int(retries))
    delay = max(0.0, float(delay))
    last = None
    last_reason = "rate_limited"
    for attempt in range(1, retries + 1):
        status, body, error = _get(url, timeout=timeout)
        last = {"status": status, "body": body, "error": repr(error) if error else None}
        rate_limited = _is_rate_limited(status, body)
        if status == 200 and not rate_limited:
            reason = None
            if "No image at the URL" in body or "Something went wrong" in body:
                reason = "no_image"
            return {
                "ok": reason is None,
                "reason": reason,
                "status": status,
                "body": body,
                "attempts": attempt,
                "lens_url": url,
                "error": last["error"],
            }
        if rate_limited or status is None or (status is not None and status >= 500):
            last_reason = "rate_limited" if rate_limited else (
                "network_error" if status is None else "server_error")
            if attempt < retries:
                time.sleep(delay)
            continue
        # Non-retryable HTTP status (e.g. 400/401/403/404/451).
        last_reason = "http_error"
        return {
            "ok": False,
            "reason": last_reason,
            "status": status,
            "body": body,
            "attempts": attempt,
            "lens_url": url,
            "error": last["error"],
        }
    return {
        "ok": False,
        "reason": last_reason,
        "status": last.get("status") if last else None,
        "body": last.get("body", "") if last else "",
        "attempts": retries,
        "lens_url": url,
        "error": last.get("error") if last else None,
    }


def parse_lens_markdown(markdown):
    """Extract visual-match titles and tab URLs from r.jina.ai Lens markdown."""
    found = []
    for regex in (VISUAL_RESULT_RE, PLAIN_GOTO_RE):
        for match in regex.finditer(markdown):
            found.append((match.start(), match.group(1).strip(), match.group(2).strip()))
    found.sort(key=lambda item: item[0])
    results = []
    seen_urls = set()
    for _, title, goto_url in found:
        if goto_url in seen_urls:
            continue
        seen_urls.add(goto_url)
        results.append({"title": title, "goto_url": goto_url})
    exact = EXACT_TAB_RE.search(markdown)
    visual = VISUAL_TAB_RE.search(markdown)
    about = ABOUT_RE.search(markdown)
    return {
        "about_results": about.group(1) if about else None,
        "exact_matches_url": exact.group(1) if exact else None,
        "visual_matches_url": visual.group(1) if visual else None,
        "results": results,
    }


def _selftest():
    parsed = parse_lens_markdown(SELFTEST_MD)
    assert parsed["about_results"] == "60"
    assert len(parsed["results"]) == 2
    assert parsed["exact_matches_url"] and "udm=48" in parsed["exact_matches_url"]
    assert parsed["visual_matches_url"] and "udm=44" in parsed["visual_matches_url"]

    # Same title, different targets must both survive; tabs without trailing params work.
    md2 = (
        "[![Image 1](blob:x) Same](https://www.google.com/goto?url=one)\n"
        "[![Image 2](blob:y) Same](https://www.google.com/goto?url=two)\n"
        "[Exact matches](https://www.google.com/search?udm=48)\n"
        "[Visual matches](https://www.google.co.uk/search?q=x&udm=44)\n"
        "About 1 result\n"
    )
    p2 = parse_lens_markdown(md2)
    assert [r["goto_url"] for r in p2["results"]] == [
        "https://www.google.com/goto?url=one",
        "https://www.google.com/goto?url=two",
    ]
    assert p2["exact_matches_url"] == "https://www.google.com/search?udm=48"
    assert p2["visual_matches_url"].endswith("udm=44")
    assert p2["about_results"] == "1"

    body, content_type = _encode_multipart({"a": "b"}, {"f": ("x.jpg", b"abc", "image/jpeg")})
    assert b'name="a"' in body and b'name="f"; filename="x.jpg"' in body
    assert b"\r\n\r\nb\r\n" in body
    assert body.endswith(b"--\r\n")
    assert content_type.startswith("multipart/form-data; boundary=")
    boundary = content_type.split("boundary=", 1)[1]
    assert body.endswith(f"--{boundary}--\r\n".encode("ascii"))

    assert _is_rate_limited(429, "")
    assert _is_rate_limited(200, "redirect to google.com/sorry/index")
    assert not _is_rate_limited(200, "Search Results")

    # fetch_lens behavior without touching the network.
    orig_get, orig_sleep = globals()["_get"], time.sleep
    sleeps = []

    def fake_sleep(secs):
        sleeps.append(secs)

    try:
        time.sleep = fake_sleep
        captures = []

        def get_sequence(seq):
            it = iter(seq)

            def fake_get(url, timeout=90):
                captures.append(url)
                return next(it)
            return fake_get

        globals()["_get"] = get_sequence([(429, "slow down", None), (429, "slow down", None),
                                          (200, SELFTEST_MD, None)])
        r = fetch_lens("https://example.com/a b.jpg", retries=4, delay=1.5, timeout=5)
        assert r["ok"] and r["attempts"] == 3 and sleeps == [1.5, 1.5]
        assert captures[0].endswith("url=https%3A%2F%2Fexample.com%2Fa%20b.jpg")

        sleeps.clear()
        globals()["_get"] = get_sequence([(429, "busy", None)] * 3)
        r = fetch_lens("https://example.com/x.jpg", retries=3, delay=2)
        assert not r["ok"] and r["reason"] == "rate_limited"
        assert r["attempts"] == 3 and r["body"] == "busy"
        assert sleeps == [2, 2]  # no sleep after the final attempt

        sleeps.clear()
        globals()["_get"] = get_sequence([(404, "not found", None)])
        r = fetch_lens("https://example.com/x.jpg", retries=3, delay=2)
        assert not r["ok"] and r["reason"] == "http_error" and r["attempts"] == 1
        assert sleeps == []

        globals()["_get"] = get_sequence([(None, "", OSError("boom"))] * 2)
        r = fetch_lens("https://example.com/x.jpg", retries=2, delay=0)
        assert not r["ok"] and r["reason"] == "network_error" and r["attempts"] == 2

        # Explicit --host imgur must still read IMGUR_CLIENT_ID from the environment.
        orig_imgur = globals()["upload_imgur"]
        orig_env = os.environ.get("IMGUR_CLIENT_ID")
        seen = {}
        try:
            def fake_imgur(path, client_id):
                seen["client_id"] = client_id
                return "https://i.imgur.com/x.jpg"
            globals()["upload_imgur"] = fake_imgur
            os.environ["IMGUR_CLIENT_ID"] = "abc123"
            url, host = upload_image(__file__, host="imgur")
            assert url == "https://i.imgur.com/x.jpg" and host == "imgur"
            assert seen["client_id"] == "abc123"
        finally:
            globals()["upload_imgur"] = orig_imgur
            if orig_env is None:
                os.environ.pop("IMGUR_CLIENT_ID", None)
            else:
                os.environ["IMGUR_CLIENT_ID"] = orig_env
    finally:
        globals()["_get"] = orig_get
        time.sleep = orig_sleep

    print("selftest ok")


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    parser = argparse.ArgumentParser(description="Google Lens by-URL through r.jina.ai")
    parser.add_argument("image", nargs="?", help="local image path or public image URL")
    parser.add_argument("--host", choices=["auto", "catbox", "imgur"], default="auto",
                        help="upload host for local images (default: auto)")
    parser.add_argument("--imgur-client-id", default=None,
                        help="Imgur Client-ID (or set IMGUR_CLIENT_ID)")
    parser.add_argument("--retries", type=int, default=6,
                        help="retry attempts for rate-limited Lens fetches")
    parser.add_argument("--delay", type=float, default=18.0,
                        help="seconds to wait between retries")
    parser.add_argument("--timeout", type=float, default=90.0)
    parser.add_argument("--json", dest="json_path", default=None,
                        help="write full JSON result to this path")
    parser.add_argument("--save-body", dest="save_body", default=None,
                        help="save the raw Lens markdown to this path")
    parser.add_argument("--selftest", action="store_true", help="offline parser self-check")
    args = parser.parse_args(argv)

    if args.selftest:
        _selftest()
        return 0

    if not args.image:
        parser.error("image path or URL is required unless --selftest is used")
    if args.retries < 1:
        parser.error("--retries must be at least 1")
    if args.delay < 0:
        parser.error("--delay must be 0 or greater")
    if args.timeout <= 0:
        parser.error("--timeout must be greater than 0")

    uploaded = False
    host = None
    if args.image.startswith("http://") or args.image.startswith("https://"):
        image_url = args.image
    else:
        if not os.path.isfile(args.image):
            parser.error(f"file not found: {args.image}")
        try:
            image_url, host = upload_image(args.image, args.host, args.imgur_client_id)
        except (RuntimeError, OSError, ValueError) as exc:
            print(f"upload failed: {exc}", file=sys.stderr)
            return 1
        uploaded = True

    fetched = fetch_lens(image_url, retries=args.retries, delay=args.delay, timeout=args.timeout)
    out = {
        "query_image": image_url,
        "uploaded": uploaded,
        "upload_host": host,
        "ok": fetched["ok"],
        "reason": fetched.get("reason"),
        "status": fetched.get("status"),
        "attempts": fetched.get("attempts"),
        "lens_url": fetched.get("lens_url"),
    }
    if fetched.get("error"):
        out["error"] = fetched["error"]
    if fetched["ok"]:
        out.update(parse_lens_markdown(fetched["body"]))
    try:
        if args.save_body and fetched.get("body"):
            with open(args.save_body, "w", encoding="utf-8") as fh:
                fh.write(fetched["body"])
            out["body_file"] = args.save_body
        if args.json_path:
            with open(args.json_path, "w", encoding="utf-8") as fh:
                json.dump(out, fh, ensure_ascii=False, indent=2)
            print(f"saved {args.json_path}", file=sys.stderr)
    except OSError as exc:
        print(f"could not write output file: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
