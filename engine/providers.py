"""Data providers. Every fetcher returns a list of bars:

    {"d": "YYYY-MM-DD", "o": float|None, "h": float|None, "l": float|None,
     "c": float, "v": float|None}

Only public, no-key endpoints are used unless a provider needs credentials.
"""
from __future__ import annotations

import csv
import io
import json
import re
import urllib.parse
from datetime import date, datetime, timedelta, timezone

from .util import (FetchError, get_json, get_text, http_get, parse_date,
                   to_float)

YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{sym}"


# --------------------------------------------------------------------------- #
# Yahoo Finance (indices, FX, futures)
# --------------------------------------------------------------------------- #
def yahoo(symbol, range_=None, interval="1d", period1=None, period2=None,
          events="splits"):
    q = {"interval": interval, "events": events}
    if range_:
        q["range"] = range_
    if period1 is not None:
        q["period1"] = int(period1)
    if period2 is not None:
        q["period2"] = int(period2)
    url = YAHOO.format(sym=urllib.parse.quote(symbol, safe="")) + "?" + urllib.parse.urlencode(q)
    js, status, final = get_json(url, retries=2)
    res = (js.get("chart") or {}).get("result")
    if not res:
        err = (js.get("chart") or {}).get("error") or {}
        raise FetchError(f"yahoo {symbol}: {err.get('description') or 'no result'}")
    r = res[0]
    ts = r.get("timestamp") or []
    q0 = ((r.get("indicators") or {}).get("quote") or [{}])[0]
    bars = []
    for i, t in enumerate(ts):
        c = _at(q0.get("close"), i)
        if c is None:
            continue
        d = datetime.fromtimestamp(t, tz=timezone.utc).date()
        o, h, l, v = (_at(q0.get("open"), i), _at(q0.get("high"), i),
                      _at(q0.get("low"), i), _at(q0.get("volume"), i))
        bars.append({"d": d.isoformat(), "o": o, "h": h, "l": l, "c": c, "v": v})
    bars.sort(key=lambda b: b["d"])
    meta = r.get("meta") or {}
    return bars, {"provider": "yahoo", "url": final, "symbol": symbol,
                  "meta": {"currency": meta.get("currency"),
                           "exchange": meta.get("fullExchangeName"),
                           "instrument": meta.get("instrumentType")}}


def _at(arr, i):
    if not arr or i >= len(arr):
        return None
    return to_float(arr[i])


# --------------------------------------------------------------------------- #
# China: Sina daily klines
# --------------------------------------------------------------------------- #
def sina_daily(symbol, datalen=1300):
    url = ("https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
           f"CN_MarketData.getKLineData?symbol={symbol}&scale=240&ma=no&datalen={datalen}")
    txt, status, final = get_text(url, retries=2)
    txt = txt.strip()
    if not txt or txt[0] != "[":
        raise FetchError(f"sina {symbol}: unexpected payload")
    rows = json.loads(re.sub(r"(\w+):", r'"\1":', txt)) if txt[1] != '"' else json.loads(txt)
    bars = []
    for r in rows:
        c = to_float(r.get("close"))
        if c is None:
            continue
        bars.append({"d": str(r.get("day"))[:10], "o": to_float(r.get("open")),
                     "h": to_float(r.get("high")), "l": to_float(r.get("low")),
                     "c": c, "v": to_float(r.get("volume"))})
    bars.sort(key=lambda b: b["d"])
    return bars, {"provider": "sina", "url": final, "symbol": symbol}


# --------------------------------------------------------------------------- #
# Korea: Naver siseJson
# --------------------------------------------------------------------------- #
def naver_daily(symbol="KOSPI", start="2016-01-01", end=None):
    end = end or date.today().isoformat()
    url = ("https://api.finance.naver.com/siseJson.naver?symbol="
           f"{symbol}&requestType=1&startTime={start.replace('-', '')}"
           f"&endTime={end.replace('-', '')}&timeframe=day")
    txt, status, final = get_text(url, retries=2)
    txt = txt.replace("'", '"')
    rows = json.loads(txt)
    bars = []
    for r in rows[1:]:
        if len(r) < 6:
            continue
        d = str(r[0])
        d = f"{d[0:4]}-{d[4:6]}-{d[6:8]}"
        c = to_float(r[4])
        if c is None:
            continue
        bars.append({"d": d, "o": to_float(r[1]), "h": to_float(r[2]),
                     "l": to_float(r[3]), "c": c, "v": to_float(r[5])})
    bars.sort(key=lambda b: b["d"])
    return bars, {"provider": "naver", "url": final, "symbol": symbol}


# --------------------------------------------------------------------------- #
# Hong Kong: Tencent kline
# --------------------------------------------------------------------------- #
def tencent_hk(symbol="hkHSI", count=1400):
    url = ("https://web.ifzq.gtimg.cn/appstock/app/hkfqkline/get?param="
           f"{symbol},day,,,{count},qfq")
    js, status, final = get_json(url, headers={"Referer": "https://gu.qq.com"}, retries=2)
    node = (js.get("data") or {}).get(symbol) or {}
    rows = node.get("day") or node.get("qfqday") or []
    bars = []
    for r in rows:
        c = to_float(r[2])
        if c is None:
            continue
        bars.append({"d": str(r[0])[:10], "o": to_float(r[1]), "h": to_float(r[3]),
                     "l": to_float(r[4]), "c": c, "v": to_float(r[5])})
    if not bars:
        raise FetchError(f"tencent {symbol}: empty")
    bars.sort(key=lambda b: b["d"])
    return bars, {"provider": "tencent", "url": final, "symbol": symbol}


# --------------------------------------------------------------------------- #
# Cboe VIX history
# --------------------------------------------------------------------------- #
def cboe_vix():
    url = "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"
    raw, status, final = http_get(url, retries=2)
    text = raw.decode("utf-8", "replace").strip().splitlines()
    bars = []
    for line in text[1:]:
        p = line.split(",")
        if len(p) < 5:
            continue
        c = to_float(p[4])
        if c is None:
            continue
        bars.append({"d": parse_date(p[0]).isoformat(), "o": to_float(p[1]),
                     "h": to_float(p[2]), "l": to_float(p[3]), "c": c, "v": None})
    bars.sort(key=lambda b: b["d"])
    return bars, {"provider": "cboe", "url": final, "symbol": "VIX"}


# --------------------------------------------------------------------------- #
# US Treasury par yield curve (official)
# --------------------------------------------------------------------------- #
def ust_yields(year=None):
    year = year or date.today().year
    url = ("https://home.treasury.gov/resource-center/data-chart-center/"
           "interest-rates/daily-treasury-rates.csv/"
           f"{year}/all?type=daily_treasury_yield_curve&field_tdr_date_value={year}"
           "&page&_format=csv")
    raw, status, final = http_get(url, retries=2)
    text = raw.decode("utf-8", "replace").strip().splitlines()
    rd = csv.DictReader(io.StringIO("\n".join(text)))
    out = []
    for row in rd:
        d = row.get("Date")
        if not d:
            continue
        out.append({"d": parse_date(d).isoformat(),
                    "y2": to_float(row.get("2 Yr")),
                    "y10": to_float(row.get("10 Yr")),
                    "y3m": to_float(row.get("3 Mo"))})
    out.sort(key=lambda r: r["d"])
    return out, {"provider": "ust", "url": final, "symbol": "par yield curve"}


# --------------------------------------------------------------------------- #
# NY Fed SOFR
# --------------------------------------------------------------------------- #
def nyfed_sofr(n=30):
    url = f"https://markets.newyorkfed.org/api/rates/secured/sofr/last/{n}.json"
    js, status, final = get_json(url, retries=2)
    rows = (js.get("refRates") or [])
    out = [{"d": r["effectiveDate"], "v": to_float(r.get("percentRate"))}
           for r in rows if r.get("percentRate") is not None]
    out.sort(key=lambda r: r["d"])
    return out, {"provider": "nyfed", "url": final, "symbol": "SOFR"}


# --------------------------------------------------------------------------- #
# FRED (optional; may be blocked from some networks)
# --------------------------------------------------------------------------- #
def fred_series(series_id, start="2015-01-01", end=None):
    end = end or date.today().isoformat()
    url = ("https://fred.stlouisfed.org/graph/fredgraph.csv?id="
           f"{series_id}&cosd={start}&coed={end}")
    raw, status, final = http_get(url, retries=1, timeout=20)
    text = raw.decode("utf-8", "replace").strip().splitlines()
    out = []
    for i, line in enumerate(text):
        p = line.split(",")
        if i == 0 or len(p) < 2:
            continue
        v = to_float(p[1])
        if v is None:
            continue
        out.append({"d": parse_date(p[0]).isoformat(), "v": v})
    if not out:
        raise FetchError(f"fred {series_id}: empty")
    return out, {"provider": "fred", "url": final, "symbol": series_id}


# --------------------------------------------------------------------------- #
# Taiwan: TWSE
# --------------------------------------------------------------------------- #
def twse_index_all(day: str):
    """All TAIEX sector indices for one trading day (type=ALL)."""
    url = ("https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?"
           f"date={day.replace('-', '')}&type=ALL&response=json")
    js, status, final = get_json(url, lax_ssl=True, retries=1, timeout=40)
    if js.get("stat") != "OK":
        raise FetchError(f"twse MI_INDEX {day}: {js.get('stat')}")
    sectors = {}
    taiex = None
    for t in js.get("tables", []):
        title = t.get("title", "")
        fields = t.get("fields", [])
        if "價格指數" not in title:
            continue
        for row in t.get("data", []):
            name = row[0].strip()
            close = to_float(row[1])
            chg_pct = to_float(row[4]) if len(row) > 4 else None
            if name == "發行量加權股價指數":
                taiex = {"c": close, "pct": chg_pct}
            sectors[name] = {"c": close, "pct": chg_pct}
    if not sectors:
        raise FetchError(f"twse MI_INDEX {day}: no index table")
    return {"date": day, "taiex": taiex, "sectors": sectors}, \
        {"provider": "twse", "url": final}


def twse_institutional(day: str):
    url = ("https://www.twse.com.tw/rwd/zh/fund/BFI82U?"
           f"dayDate={day.replace('-', '')}&response=json")
    js, status, final = get_json(url, lax_ssl=True, retries=1, timeout=30)
    if js.get("stat") != "OK":
        raise FetchError(f"twse BFI82U {day}: {js.get('stat')}")
    rows = []
    for r in js.get("data", []):
        rows.append({"name": r[0].strip(), "buy": to_float(r[1]),
                     "sell": to_float(r[2]), "net": to_float(r[3])})
    return {"date": day, "rows": rows}, {"provider": "twse", "url": final}


def twse_margin(day: str):
    url = ("https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN?"
           f"selectType=ALL&date={day.replace('-', '')}&response=json")
    js, status, final = get_json(url, lax_ssl=True, retries=1, timeout=30)
    if js.get("stat") != "OK":
        raise FetchError(f"twse MI_MARGN {day}: {js.get('stat')}")
    out = {"date": day, "margin_units": None, "short_units": None,
           "margin_value": None, "raw": []}
    for t in js.get("tables", []):
        for r in t.get("data", []):
            label = r[0].strip()
            if "融資(交易單位)" in label:
                out["margin_units"] = {"today": to_float(r[5]), "prev": to_float(r[4])}
            elif "融券(交易單位)" in label:
                out["short_units"] = {"today": to_float(r[5]), "prev": to_float(r[4])}
            elif "融資金額(仟元)" in label:
                out["margin_value"] = {"today": to_float(r[5]), "prev": to_float(r[4])}
    return out, {"provider": "twse", "url": final}


def twse_taiex_history(months=6, end: date | None = None):
    """TAIEX daily OHLC per month from TWSE MI_5MINS_HIST (backup for Yahoo)."""
    end = end or date.today()
    bars, last_url = [], ""
    y, m = end.year, end.month
    for _ in range(months):
        d = f"{y}{m:02d}01"
        url = ("https://www.twse.com.tw/rwd/en/TAIEX/MI_5MINS_HIST?"
               f"date={d}&response=json")
        try:
            js, status, final = get_json(url, lax_ssl=True, retries=1, timeout=30)
            last_url = final
            if js.get("stat") == "OK":
                for r in js.get("data", []):
                    try:
                        day = parse_date(r[0]).isoformat()
                    except ValueError:
                        continue
                    c = to_float(r[4])
                    if c is None:
                        continue
                    bars.append({"d": day, "o": to_float(r[1]), "h": to_float(r[2]),
                                 "l": to_float(r[3]), "c": c, "v": None})
        except FetchError:
            pass
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    if not bars:
        raise FetchError("twse taiex history: empty")
    bars.sort(key=lambda b: b["d"])
    return bars, {"provider": "twse", "url": last_url, "symbol": "TAIEX"}


def tpex_month(year: int, month: int):
    url = ("https://www.tpex.org.tw/www/zh-tw/indexInfo/inx?"
           f"date={year}%2F{month:02d}%2F01&response=json")
    js, status, final = get_json(url, lax_ssl=True, retries=1, timeout=30)
    bars = []
    for t in js.get("tables", []):
        for r in t.get("data", []):
            if len(r) < 5:
                continue
            c = to_float(r[4])
            if c is None:
                continue
            bars.append({"d": parse_date(r[0]).isoformat(), "o": to_float(r[1]),
                         "h": to_float(r[2]), "l": to_float(r[3]), "c": c, "v": None})
    if not bars:
        raise FetchError(f"tpex {year}-{month}: empty")
    return bars, {"provider": "tpex", "url": final, "symbol": "TPEX"}


def tpex_history(months=70, end: date | None = None):
    end = end or date.today()
    allbars, urls = [], []
    y, m = end.year, end.month
    for _ in range(months):
        try:
            bars, prov = tpex_month(y, m)
            allbars.extend(bars)
            urls.append(prov["url"])
        except FetchError:
            pass
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    seen, out = set(), []
    for b in sorted(allbars, key=lambda x: x["d"]):
        if b["d"] in seen:
            continue
        seen.add(b["d"])
        out.append(b)
    if not out:
        raise FetchError("tpex history: empty")
    return out, {"provider": "tpex", "url": urls[-1] if urls else "", "symbol": "TPEX",
                 "requests": len(urls)}


# --------------------------------------------------------------------------- #
# TAIFEX TX night session (after-hours)
# --------------------------------------------------------------------------- #
_TD = re.compile(r"<td[^>]*>(.*?)</td>", re.S)
_TAG = re.compile(r"<[^>]+>")


def _cells(row_html):
    return [_TAG.sub("", c).replace("&nbsp;", " ").strip() for c in _TD.findall(row_html)]


def _signed(text):
    """Parse TAIFEX signed numbers: ▲1538 / ▼-42 / -0.5 / 3.99%."""
    if text is None:
        return None
    s = str(text).strip()
    if not s or s in ("-", "--"):
        return None
    sign = 1
    if s.startswith("▲") or s.startswith("+"):
        s = s[1:]
    elif s.startswith("▼"):
        sign, s = -1, s[1:]
    v = to_float(s)
    return None if v is None else sign * abs(v)


def taifex_tx(day: str | None = None):
    """After-hours TX contract with the largest turnover for the latest session.

    TAIFEX ships two tables on this page: the regular session and the
    after-hours session. We only parse the after-hours table and never mix it
    into any spot series (SOP 4.7).
    """
    url = ("https://www.taifex.com.tw/cht/3/futDailyMarketReport?"
           "queryType=2&marketCode=1&commodity_id=TX")
    if day:
        url += f"&queryDate={day}"
    html, status, final = get_text(url, retries=1, timeout=40)
    parts = html.split("<table")
    target, ctx_text = None, ""
    for i, p in enumerate(parts[1:], start=1):
        before = _TAG.sub(" ", parts[i - 1][-800:])
        if "盤後" in before:
            body = p[:p.find("</table>")] if "</table>" in p else p[:40000]
            target, ctx_text = body, before
            break
    if target is None:
        raise FetchError("taifex: after-hours table not found")

    text_all = _TAG.sub(" ", html).replace("&nbsp;", " ")
    text_all = re.sub(r"\s+", " ", text_all)
    m = re.search(r"(\d{4}/\d{1,2}/\d{1,2})\s+(\d{2}:\d{2})\s*[~～\-]\s*(?:次日)?\s*(\d{2}:\d{2})", text_all)
    window = f"{m.group(1)} {m.group(2)}～{m.group(3)}" if m else ""

    headers = [_TAG.sub("", h).replace("&nbsp;", " ").replace("\n", "").strip()
               for h in re.findall(r"<th[^>]*>(.*?)</th>", target, re.S)]
    best = None
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", target, re.S):
        cells = _cells(row)
        if len(cells) < 10 or cells[0] != "TX":
            continue
        # The published table sometimes drops the volume/settlement columns, so
        # the last six cells are anchored from the right (SOP: no invented data).
        tail = cells[-6:]
        rec = {
            "month": cells[1].replace("\n", "").replace(" ", ""),
            "open": to_float(cells[2]), "high": to_float(cells[3]),
            "low": to_float(cells[4]), "close": to_float(cells[5]),
            "change": _signed(cells[6]),
            "change_pct": _signed((cells[7] or "").replace("%", "")),
            "settlement": to_float(tail[0]),
            "open_interest": to_float(tail[1]),
            "bid": to_float(tail[2]), "ask": to_float(tail[3]),
            "hist_high": to_float(tail[4]), "hist_low": to_float(tail[5]),
            "volume": (to_float(cells[8]) if len(cells) == len(headers) else None),
            "window": window, "headers": headers,
        }
        if rec["close"] is None:
            continue
        score = rec["volume"] if rec["volume"] is not None else (rec["open_interest"] or 0)
        if best is None or score > (best.get("_score") or 0):
            rec["_score"] = score
            best = rec
    if not best:
        raise FetchError("taifex: no TX row parsed")
    best.pop("_score", None)
    return best, {"provider": "taifex", "url": final}


# --------------------------------------------------------------------------- #
# Shioaji (optional Taiwan backup; needs local login + certificate)
# --------------------------------------------------------------------------- #
def shioaji_available():
    try:
        import shioaji  # noqa: F401
    except Exception:
        return False, "shioaji package not installed"
    import os
    if not os.environ.get("SHIOAJI_API_KEY"):
        return False, "SHIOAJI_API_KEY / SECRET not configured"
    return True, "ready"


def shioaji_taiex_daily(start="2021-01-01", end=None):
    """TAIEX daily bars via Shioaji kbars (requires credentials)."""
    import shioaji as sj
    import os
    end = end or date.today().isoformat()
    api = sj.Shioaji(simulation=False)
    api.login(api_key=os.environ["SHIOAJI_API_KEY"],
              secret_key=os.environ["SHIOAJI_SECRET_KEY"])
    try:
        contract = api.Contracts.Indexs.TSE["001"]  # TAIEX
        kb = api.kbars(contract, start=start, end=end)
        bars = []
        for ts, o, h, l, c, v in zip(kb.ts, kb.Open, kb.High, kb.Low, kb.Close, kb.Volume):
            d = datetime.fromtimestamp(ts / 1e9, tz=timezone(timedelta(hours=8))).date()
            bars.append({"d": d.isoformat(), "o": float(o), "h": float(h),
                         "l": float(l), "c": float(c), "v": float(v)})
        return bars, {"provider": "shioaji", "url": "shioaji:kbars",
                      "symbol": "TAIEX"}
    finally:
        try:
            api.logout()
        except Exception:
            pass

