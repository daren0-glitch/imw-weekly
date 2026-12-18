"""Low-level helpers: HTTP with retry/gzip, date math, numeric safety."""
from __future__ import annotations

import gzip
import io
import json
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36")

_LAX = ssl.create_default_context()
_LAX.check_hostname = False
_LAX.verify_mode = ssl.CERT_NONE


class FetchError(Exception):
    pass


def http_get(url, headers=None, timeout=25, retries=2, backoff=1.0, lax_ssl=False):
    """GET with bounded retries. Returns (bytes, status, final_url)."""
    hdrs = {
        "User-Agent": UA,
        "Accept": "*/*",
        "Accept-Language": "en-US,en;q=0.9,zh-TW;q=0.8",
        "Accept-Encoding": "gzip, deflate",
    }
    if headers:
        hdrs.update(headers)
    last = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=hdrs)
            ctx = _LAX if lax_ssl else ssl.create_default_context()
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                return raw, r.status, r.geturl()
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code in (400, 403, 404, 410):
                break
        except Exception as e:  # noqa: BLE001 - network variety
            last = f"{type(e).__name__}: {e}"
        if attempt < retries:
            time.sleep(backoff * (attempt + 1))
    raise FetchError(f"{url} -> {last}")


def get_json(url, headers=None, **kw):
    raw, status, final = http_get(url, headers=headers, **kw)
    return json.loads(raw.decode("utf-8", "replace")), status, final


def get_text(url, encoding="utf-8", headers=None, **kw):
    raw, status, final = http_get(url, headers=headers, **kw)
    return raw.decode(encoding, "replace"), status, final


def now_utc():
    return datetime.now(timezone.utc)


def iso(d):
    return d.isoformat() if isinstance(d, date) else str(d)


def parse_date(s):
    s = s.strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y%m%d", "%m/%d/%Y", "%Y-%m-%dT%H:%M:%S%z"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"unparsable date: {s!r}")


def iso_week(d: date):
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def iso_week_monday(d: date):
    return d - timedelta(days=d.weekday())


def fnum(x, nd=0):
    """Format a number with thousands separators; '-' when missing."""
    if x is None:
        return "-"
    try:
        if nd == 0:
            return f"{x:,.0f}"
        return f"{x:,.{nd}f}"
    except (TypeError, ValueError):
        return "-"


def safe_div(a, b):
    if a is None or b in (None, 0):
        return None
    return a / b


def pct_change(a, b):
    if a is None or b in (None, 0):
        return None
    return (a / b - 1.0) * 100.0


def to_float(x):
    if x is None:
        return None
    if isinstance(x, (int, float)):
        v = float(x)
    else:
        s = str(x).replace(",", "").replace("%", "").strip()
        if s in ("", "-", "--", "N/A", "null", "None"):
            return None
        try:
            v = float(s)
        except ValueError:
            return None
    if v != v or v in (float("inf"), float("-inf")):
        return None
    return v
