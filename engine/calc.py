"""Indicator math, following the IMW SOP 7.x definitions exactly.

Weekly: linear-weighted moving average (LEGACY_WEIGHTED), EMA(12/26/9) MACD with
Histogram = DIF - Signal (no x2), KD(9,3,3) seeded at 50.
Monthly: MACD on monthly closes only. Moving averages are weekly-only by
decision: no monthly SMA36/60/120/240 is computed or reported.
"""
from __future__ import annotations

from datetime import date
from typing import Iterable

from .util import iso_week, parse_date


# --------------------------------------------------------------------------- #
# Aggregation
# --------------------------------------------------------------------------- #
def to_weekly(bars):
    """Aggregate daily bars into ISO-week bars (SOP 7.1)."""
    buckets = {}
    order = []
    for b in sorted(bars, key=lambda x: x["d"]):
        d = parse_date(b["d"])
        wk = iso_week(d)
        if wk not in buckets:
            buckets[wk] = {"week": wk, "start": b["d"], "end": b["d"],
                           "o": b["o"], "h": b["h"], "l": b["l"], "c": b["c"],
                           "v": b["v"], "days": 1, "dates": [b["d"]]}
            order.append(wk)
        else:
            w = buckets[wk]
            w["end"] = b["d"]
            w["days"] += 1
            w["dates"].append(b["d"])
            for k in ("h", "l"):
                if b[k] is not None:
                    w[k] = b[k] if w[k] is None else (max if k == "h" else min)(w[k], b[k])
            if w["o"] is None:
                w["o"] = b["o"]
            w["c"] = b["c"]
            if b["v"] is not None:
                w["v"] = (w["v"] or 0) + b["v"]
    return [buckets[k] for k in order]


def to_monthly(bars):
    buckets, order = {}, []
    for b in sorted(bars, key=lambda x: x["d"]):
        key = b["d"][:7]
        if key not in buckets:
            buckets[key] = {"month": key, "start": b["d"], "end": b["d"],
                            "o": b["o"], "h": b["h"], "l": b["l"], "c": b["c"],
                            "v": b["v"], "days": 1}
            order.append(key)
        else:
            m = buckets[key]
            m["end"] = b["d"]
            m["days"] += 1
            for k in ("h", "l"):
                if b[k] is not None:
                    m[k] = b[k] if m[k] is None else (max if k == "h" else min)(m[k], b[k])
            if m["o"] is None:
                m["o"] = b["o"]
            m["c"] = b["c"]
            if b["v"] is not None:
                m["v"] = (m["v"] or 0) + b["v"]
    return [buckets[k] for k in order]


# --------------------------------------------------------------------------- #
# Moving averages
# --------------------------------------------------------------------------- #
def wma(values, n):
    """Linear weighted MA: sum(i * x_i) / sum(i), newest heaviest (SOP 7.2)."""
    out = [None] * len(values)
    if n <= 0:
        return out
    denom = n * (n + 1) / 2
    for i in range(n - 1, len(values)):
        window = values[i - n + 1:i + 1]
        if any(v is None for v in window):
            continue
        out[i] = sum((j + 1) * v for j, v in enumerate(window)) / denom
    return out


def sma(values, n):
    out = [None] * len(values)
    for i in range(n - 1, len(values)):
        window = values[i - n + 1:i + 1]
        if any(v is None for v in window):
            continue
        out[i] = sum(window) / n
    return out


def ema(values, n):
    out = [None] * len(values)
    k = 2 / (n + 1)
    prev = None
    for i, v in enumerate(values):
        if v is None:
            out[i] = prev
            continue
        prev = v if prev is None else v * k + prev * (1 - k)
        out[i] = prev
    return out


def macd(values, fast=12, slow=26, signal=9):
    ef, es = ema(values, fast), ema(values, slow)
    dif = [None if (a is None or b is None) else a - b for a, b in zip(ef, es)]
    dea = ema([d for d in dif], signal)
    hist = [None if (a is None or b is None) else a - b for a, b in zip(dif, dea)]
    return dif, dea, hist


def kd(highs, lows, closes, n=9, ks=3, ds=3):
    """Recursive 9/3/3 stochastic seeded at 50 (SOP 7.4)."""
    k_list, d_list, rsv_list = [], [], []
    prev_k = prev_d = 50.0
    for i in range(len(closes)):
        if i < n - 1:
            k_list.append(None); d_list.append(None); rsv_list.append(None)
            continue
        hh = max([h for h in highs[i - n + 1:i + 1] if h is not None], default=None)
        ll = min([l for l in lows[i - n + 1:i + 1] if l is not None], default=None)
        if hh is None or ll is None or closes[i] is None:
            k_list.append(None); d_list.append(None); rsv_list.append(None)
            continue
        rsv = 50.0 if hh == ll else (closes[i] - ll) / (hh - ll) * 100.0
        prev_k = prev_k * (ks - 1) / ks + rsv / ks
        prev_d = prev_d * (ds - 1) / ds + prev_k / ds
        k_list.append(prev_k); d_list.append(prev_d); rsv_list.append(rsv)
    return k_list, d_list, rsv_list


# --------------------------------------------------------------------------- #
# Structure helpers
# --------------------------------------------------------------------------- #
def slope(series, idx=-1):
    vals = [v for v in series if v is not None]
    if len(vals) < 2:
        return None
    return vals[-1] - vals[-2]


def pos_label(price, ma):
    if price is None or ma is None:
        return "資料不足"
    return "價上" if price >= ma else "價下"


def trend_word(s):
    if s is None:
        return "-"
    return "升" if s > 0 else ("降" if s < 0 else "持平")


def cross_state(fast_s, slow_s, prev_fast, prev_slow):
    if None in (fast_s, slow_s, prev_fast, prev_slow):
        return "資料不足"
    if prev_fast <= prev_slow and fast_s > slow_s:
        return "本週黃金交叉"
    if prev_fast >= prev_slow and fast_s < slow_s:
        return "本週死亡交叉"
    return "本週無新交叉"


def zero_axis_state(dif_now, dif_prev):
    if dif_now is None or dif_prev is None:
        return "資料不足"
    if dif_prev <= 0 < dif_now:
        return "本週上穿零軸"
    if dif_prev >= 0 > dif_now:
        return "本週下穿零軸"
    return "零軸上" if dif_now >= 0 else "零軸下"


def hist_direction(hist, look=3):
    vals = [v for v in hist[-look:] if v is not None]
    if len(vals) < look:
        return "資料不足"
    if all(vals[i] < vals[i + 1] for i in range(len(vals) - 1)):
        return f"↑連續{look}週遞增"
    if all(vals[i] > vals[i + 1] for i in range(len(vals) - 1)):
        return f"↓連續{look}週遞減"
    return "方向混合"


def pivot_points(closes, span=2):
    """Confirmed swing highs/lows: local extreme that holds for `span` bars each side."""
    out = []
    for i in range(span, len(closes) - span):
        window = [closes[j] for j in range(i - span, i + span + 1)
                  if closes[j] is not None]
        if len(window) < 2 * span + 1:
            continue
        c = closes[i]
        if c == max(window):
            out.append((i, "high", c))
        elif c == min(window):
            out.append((i, "low", c))
    return out


def divergences(weeks, dif, lookback=52):
    """Top/bottom divergence between adjacent confirmed swing closes (SOP 7.5)."""
    if len(weeks) < 26:
        return {"available": False, "reason": "週線不足26根", "top": 0, "bottom": 0,
                "events": []}
    start = max(0, len(weeks) - lookback)
    closes = [w["c"] for w in weeks]
    seg = closes[start:]
    piv = pivot_points(seg, span=2)
    events, tops, bottoms = [], 0, 0
    for a, b in zip(piv, piv[1:]):
        if a[1] != b[1]:
            continue
        ia, ib = start + a[0], start + b[0]
        if dif[ia] is None or dif[ib] is None:
            continue
        if a[1] == "high" and b[2] > a[2] and dif[ib] < dif[ia]:
            tops += 1
            events.append({"type": "頂背離", "from": weeks[ia]["end"], "to": weeks[ib]["end"],
                           "price_from": a[2], "price_to": b[2],
                           "dif_from": dif[ia], "dif_to": dif[ib],
                           "confirmable_at": weeks[min(ib + 2, len(weeks) - 1)]["end"]})
        if a[1] == "low" and b[2] < a[2] and dif[ib] > dif[ia]:
            bottoms += 1
            events.append({"type": "底背離", "from": weeks[ia]["end"], "to": weeks[ib]["end"],
                           "price_from": a[2], "price_to": b[2],
                           "dif_from": dif[ia], "dif_to": dif[ib],
                           "confirmable_at": weeks[min(ib + 2, len(weeks) - 1)]["end"]})
    return {"available": True, "top": tops, "bottom": bottoms,
            "events": events[-6:]}


def last_n_range(weeks, n=13):
    seg = weeks[-n:]
    highs = [w["h"] for w in seg if w.get("h") is not None]
    lows = [w["l"] for w in seg if w.get("l") is not None]
    return (max(highs) if highs else None, min(lows) if lows else None, len(seg))


def drawdown_from_52w_high(weeks):
    seg = [w for w in weeks[-52:] if w["c"] is not None]
    if len(seg) < 26:
        return None, None
    hi = max(w["c"] for w in seg)
    return (seg[-1]["c"] / hi - 1) * 100, hi
