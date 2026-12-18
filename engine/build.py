"""Build one immutable weekly snapshot (numbers + provenance) for rendering."""
from __future__ import annotations

import hashlib
import json
import os
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

from . import calc, providers
from .universe import CORE_SIX, EXTRA, MARKETS, MONTHLY_SYMBOL
from .util import FetchError, iso_week, parse_date, to_float

ENGINE_VERSION = "IMW-IND-3.0.0"
TPE = timezone(timedelta(hours=8))


# --------------------------------------------------------------------------- #
# Provider dispatch
# --------------------------------------------------------------------------- #
def _fetch_chain(chain, as_of=None):
    attempts = []
    for kind, arg in chain:
        try:
            if kind == "yahoo":
                bars, prov = providers.yahoo(arg, range_="5y")
            elif kind == "sina":
                bars, prov = providers.sina_daily(arg)
            elif kind == "naver":
                bars, prov = providers.naver_daily(arg)
            elif kind == "tencent":
                bars, prov = providers.tencent_hk(arg)
            elif kind == "tpex":
                bars, prov = providers.tpex_history(40, as_of)
            elif kind == "cboe":
                bars, prov = providers.cboe_vix()
            elif kind == "ust":
                rows, prov = providers.ust_yields()
                bars = [{"d": r["d"], "o": None, "h": None, "l": None,
                         "c": r[arg], "v": None} for r in rows if r.get(arg)]
            elif kind == "fred":
                rows, prov = providers.fred_series(arg, start="2015-01-01")
                bars = [{"d": r["d"], "o": None, "h": None, "l": None,
                         "c": r["v"], "v": None} for r in rows]
            elif kind == "twse_taiex":
                bars, prov = providers.twse_taiex_history(3)
            elif kind == "shioaji":
                ok, msg = providers.shioaji_available()
                if not ok:
                    raise FetchError(f"shioaji unavailable: {msg}")
                bars, prov = providers.shioaji_taiex_daily()
            else:
                raise FetchError(f"unknown provider {kind}")
            if not bars:
                raise FetchError("empty series")
            attempts.append({"provider": kind, "ok": True, "url": prov.get("url"),
                             "bars": len(bars)})
            return bars, prov, attempts
        except Exception as e:  # noqa: BLE001
            attempts.append({"provider": kind, "ok": False,
                             "error": f"{type(e).__name__}: {e}"})
    return None, None, attempts


# --------------------------------------------------------------------------- #
# Per-market computation
# --------------------------------------------------------------------------- #
def _quality(bars_daily, weeks, market):
    ohlc_missing = sum(1 for b in bars_daily if b["h"] is None or b["l"] is None)
    if len(bars_daily) < 120:
        return "LIMITED"
    if ohlc_missing > len(bars_daily) * 0.2 or len(weeks) < 30:
        return "PARTIAL"
    return "VERIFIED"


def _note(m, w, macd_d, kd_d):
    if m["close"] is None:
        return "本期未取得有效行情，暫不判讀。"
    below20 = w.get("wma20") is not None and m["close"] < w["wma20"]
    below60 = w.get("wma60") is not None and m["close"] < w["wma60"]
    dif_up = macd_d.get("dif_dir") == "上升"
    k_up = kd_d.get("k_dir") == "上升"
    chg = m.get("week_chg_pct")
    if below20 and below60 and not dif_up:
        base = "本週續弱，週收仍在20／60週線下，修復尚未完成。"
    elif below20 and dif_up:
        base = "週收仍在20週線下，但DIF回升，修復訊號待確認。"
    elif not below20 and dif_up:
        base = "週收在20週線上，DIF同步上升，短线結構偏多。"
    elif below20:
        base = "週收在20週線下，DIF續弱，反彈仍屬壓力測試。"
    else:
        base = "週收在20週線上，動能轉為整理。"
    if k_up and not dif_up and below20:
        base = "K值回升，但DIF續降；週收仍在20週線下，修復尚待確認。"
    if chg is not None and abs(chg) < 1:
        base = "本週變動不到1%，" + base[3:] if base.startswith("本週") else base
    return base


def compute_market(mk, bars, as_of):
    weeks = calc.to_weekly(bars)
    closes = [w["c"] for w in weeks]
    highs = [w["h"] for w in weeks]
    lows = [w["l"] for w in weeks]

    out = {"key": mk["key"], "name": mk["name"], "group": mk["group"],
           "kind": mk["kind"], "dp": mk["dp"]}
    out["bar_count_daily"] = len(bars)
    out["bar_count_weekly"] = len(weeks)
    if not weeks:
        out.update({"status": "NO_DATA", "close": None, "quality": "LIMITED"})
        return out

    last = weeks[-1]
    prev = weeks[-2] if len(weeks) > 1 else None
    out.update({
        "as_of": last["end"],
        "week": last["week"],
        "week_start": last["start"],
        "week_days": last["days"],
        "close": last["c"],
        "week_open": last["o"], "week_high": last["h"], "week_low": last["l"],
        "week_volume": last["v"],
        "history_start": weeks[0]["start"],
        "week_chg_pct": (last["c"] / prev["c"] - 1) * 100 if prev and prev["c"] else None,
        "quality": _quality(bars, weeks, mk),
        "partial_week": last["days"] < 3,
    })

    w = {}
    for n in (5, 10, 20, 60):
        s = calc.wma(closes, n)
        w[f"wma{n}"] = s[-1] if s and s[-1] is not None else None
        w[f"wma{n}_slope"] = calc.slope(s)
        w[f"wma{n}_pos"] = calc.pos_label(last["c"], s[-1] if s else None)
    w["wma20_trend"] = calc.trend_word(w["wma20_slope"])
    w["wma60_trend"] = calc.trend_word(w["wma60_slope"])
    out["wma"] = w

    dif, dea, hist = calc.macd(closes)
    macd_d = {
        "dif": dif[-1], "dea": dea[-1], "hist": hist[-1],
        "dif_prev": dif[-2] if len(dif) > 1 else None,
        "dif_dir": ("上升" if (dif[-1] is not None and dif[-2] is not None
                              and dif[-1] > dif[-2]) else
                    "下降" if (dif[-1] is not None and dif[-2] is not None) else "資料不足"),
        "zero": calc.zero_axis_state(dif[-1] if dif else None,
                                     dif[-2] if len(dif) > 1 else None),
        "cross": calc.cross_state(dif[-1] if dif else None, dea[-1] if dea else None,
                                  dif[-2] if len(dif) > 1 else None,
                                  dea[-2] if len(dea) > 1 else None),
        "hist_dir": calc.hist_direction(hist, 3),
        "hist_tail": [h for h in hist[-3:] if h is not None],
        "warmup": min(len(closes), 60),
    }
    out["macd"] = macd_d

    k_list, d_list, _ = calc.kd(highs, lows, closes)
    k_now = k_list[-1] if k_list else None
    k_prev = k_list[-2] if len(k_list) > 1 else None
    d_now = d_list[-1] if d_list else None
    d_prev = d_list[-2] if len(d_list) > 1 else None
    kd_ok = len([c for c in closes if c is not None]) >= 26 and k_now is not None
    kd_d = {"available": kd_ok, "k": k_now, "d": d_now,
            "k_dir": ("上升" if kd_ok and k_prev is not None and k_now > k_prev else
                      "下降" if kd_ok and k_prev is not None else "資料不足"),
            "d_dir": ("上升" if kd_ok and d_prev is not None and d_now > d_prev else
                      "下降" if kd_ok and d_prev is not None else "資料不足"),
            "cross": calc.cross_state(k_now, d_now, k_prev, d_prev) if kd_ok else "資料不足",
            "zone": (("低檔（K<20）" if k_now < 20 else "高檔（K>80）" if k_now > 80 else "中間區")
                     if kd_ok else "資料不足")}
    out["kd"] = kd_d

    hi13, lo13, used = calc.last_n_range(weeks, 13)
    out["range13"] = {"high": hi13, "low": lo13, "weeks": used}

    out["divergence"] = calc.divergences(weeks, dif, 52)

    # 價量：price up but volume below prior 7-week average
    pv = {"available": False}
    vols = [wk["v"] for wk in weeks[:-1][-7:] if wk.get("v")]
    if last.get("v") and len(vols) == 7 and prev and last["c"] > prev["c"]:
        avg7 = sum(vols) / 7
        pv = {"available": True, "week_volume": last["v"], "avg7": avg7,
              "shrink": last["v"] < avg7}
    elif last.get("v"):
        pv = {"available": True, "week_volume": last["v"], "avg7": None,
              "shrink": None}
    out["price_volume"] = pv

    regime = "資料不足"
    if w["wma20"] is not None and w["wma60"] is not None:
        if last["c"] >= w["wma20"] and (w["wma20_slope"] or 0) > 0 and last["c"] >= w["wma60"]:
            regime = "偏多"
        elif last["c"] < w["wma20"] and last["c"] < w["wma60"] and (w["wma20_slope"] or 0) < 0:
            regime = "偏空"
        else:
            regime = "整理"
    out["regime"] = regime

    # yields are quoted in percent: show basis points, never a percent change
    if mk["kind"] == "yield":
        out["value"] = out["close"] * 100 if out["close"] is not None else None
        out["value_unit"] = "bp"
        out["week_chg_pct"] = None
        out["week_chg_bp"] = ((last["c"] - prev["c"]) * 100
                              if prev and last["c"] is not None and prev["c"] is not None else None)
        if macd_d["dif"] is not None:
            macd_d["dif_bp"] = macd_d["dif"] * 100
        if len(weeks) < 60:
            macd_d["dif"] = None
            macd_d["dif_dir"] = "資料不足"
    else:
        out["value"] = out["close"]
        out["value_unit"] = ""
        out["week_chg_bp"] = None

    dd, hi52 = calc.drawdown_from_52w_high(weeks)
    out["drawdown_52w"] = {"pct": dd, "week_close_high": hi52}
    out["note"] = _note(out, w, macd_d, kd_d)
    out["weekly_tail"] = [{"week": x["week"], "d": x["end"], "c": x["c"]}
                          for x in weeks[-60:]]
    return out


# --------------------------------------------------------------------------- #
# Monthly series for the six core markets
# --------------------------------------------------------------------------- #
def compute_monthly(key, as_of):
    sym = MONTHLY_SYMBOL[key]
    p1 = int(datetime(1990, 1, 1, tzinfo=timezone.utc).timestamp())
    p2 = int(datetime(as_of.year, as_of.month, as_of.day, tzinfo=timezone.utc).timestamp()) + 86400
    bars, prov = providers.yahoo(sym, interval="1mo", period1=p1, period2=p2)
    months = calc.to_monthly(bars)
    as_of_m = as_of.strftime("%Y-%m")
    completed = [m for m in months if m["month"] < as_of_m]
    if not completed:
        raise FetchError(f"monthly {key}: no completed month")
    closes_all = [m["c"] for m in months]
    dif, dea, hist = calc.macd(closes_all)
    idx_last_completed = len(completed) - 1
    out = {
        "key": key,
        "months_total": len(months),
        "completed_months": len(completed),
        "last_completed_month": completed[-1]["month"],
        "last_completed_close": completed[-1]["c"],
        "dif": dif[idx_last_completed] if idx_last_completed < len(dif) else None,
        "hist": hist[idx_last_completed] if idx_last_completed < len(hist) else None,
        "dif_prev": dif[idx_last_completed - 1] if idx_last_completed >= 1 else None,
        "hist_prev": hist[idx_last_completed - 1] if idx_last_completed >= 1 else None,
        "current_month": (months[-1]["month"] if months and months[-1]["month"] == as_of_m else None),
        "current_dif": (dif[-1] if months and months[-1]["month"] == as_of_m else None),
        "current_hist": (hist[-1] if months and months[-1]["month"] == as_of_m else None),
        "current_close": (months[-1]["c"] if months and months[-1]["month"] == as_of_m else None),
        "history_start": months[0]["month"],
        "provider": prov.get("provider"), "url": prov.get("url"),
        "dp": next(m["dp"] for m in MARKETS if m["key"] == key),
    }
    # normalised distance to zero axis (bps of the month close)
    ref = completed[-1]["c"]
    out["dif_bp"] = (out["dif"] / ref * 10000) if (out["dif"] is not None and ref) else None
    out["dif_dir"] = ("上升" if (out["dif"] is not None and out["dif_prev"] is not None
                                and out["dif"] > out["dif_prev"]) else
                      "下降" if out["dif"] is not None and out["dif_prev"] is not None else "-")
    out["zero"] = ("零軸上" if (out["dif"] or 0) >= 0 else "零軸下") if out["dif"] is not None else "-"

    # completed-month SMAs
    cvals = [m["c"] for m in completed]
    mas = {}
    for n in (36, 60, 120, 240):
        s = calc.sma(cvals, n)
        mas[f"ma{n}"] = s[-1] if s and s[-1] is not None else None
        mas[f"ma{n}_slope"] = calc.slope(s)
    out["ma"] = mas
    latest_close = out["close_for_bias"] = None
    return out


# --------------------------------------------------------------------------- #
# Liquidity dashboard
# --------------------------------------------------------------------------- #
def build_liquidity(as_of):
    items = []

    def add(key, name, value, unit, ref_note, url, prov, day, prev=None, delta=None):
        items.append({"key": key, "name": name, "value": value, "unit": unit,
                      "as_of": day, "prev": prev, "delta": delta,
                      "note": ref_note, "url": url, "provider": prov})

    # VIX
    try:
        bars, prov = providers.cboe_vix()
        bars = [b for b in bars if b["d"] <= as_of.isoformat()]
        last, prev5 = bars[-1], bars[-6] if len(bars) > 6 else None
        add("VIX", "VIX", last["c"], "點", "", prov["url"], "cboe", last["d"],
            prev5["c"] if prev5 else None,
            (last["c"] - prev5["c"]) if prev5 else None)
    except Exception as e:  # noqa: BLE001
        add("VIX", "VIX", None, "點", f"取得失敗：{type(e).__name__}", "", "-", None)

    # HY OAS / STLFSI / NFCI / IORB via FRED (optional). FRED is unreachable from
    # some networks; after one hard failure the rest are skipped, not retried.
    fred_down = False
    for sid, name, unit, scale in [
        ("BAMLH0A0HYM2", "美國高收益債OAS", "bp", 100),
        ("STLFSI4", "St. Louis金融壓力指數", "百分之一指數單位", 100),
        ("NFCI", "Chicago金融情勢指數", "百分之一指數單位", 100),
        ("IORB", "準備金利率IORB", "bp", 100),
    ]:
        if fred_down:
            add(sid, name, None, unit, "FRED 端點本期不可用（已跳過重試）", "", "-", None)
            continue
        try:
            rows, prov = providers.fred_series(sid, start=(as_of - timedelta(days=120)).isoformat(),
                                               end=as_of.isoformat())
            rows = [r for r in rows if r["d"] <= as_of.isoformat()]
            last = rows[-1]
            prev = rows[-6] if len(rows) > 6 else None
            add(sid, name, last["v"] * scale if scale != 1 else last["v"], unit, "",
                prov["url"], "fred", last["d"], prev["v"] * scale if prev else None,
                (last["v"] - prev["v"]) * scale if prev else None)
        except Exception as e:  # noqa: BLE001
            msg = f"{type(e).__name__}: {e}"
            if "URLError" in msg or "timed out" in msg or "connection" in msg.lower():
                fred_down = True
            add(sid, name, None, unit,
                "FRED 端點本期不可用" if fred_down else f"取得失敗：{type(e).__name__}",
                "", "-", None)

    # SOFR via NY Fed
    try:
        rows, prov = providers.nyfed_sofr(30)
        rows = [r for r in rows if r["d"] <= as_of.isoformat()]
        last = rows[-1]
        prev = rows[-6] if len(rows) > 6 else None
        add("SOFR", "SOFR", last["v"] * 100, "bp", "", prov["url"], "nyfed", last["d"],
            prev["v"] * 100 if prev else None,
            (last["v"] - prev["v"]) * 100 if prev else None)
    except Exception as e:  # noqa: BLE001
        add("SOFR", "SOFR", None, "bp", f"取得失敗：{type(e).__name__}", "", "-", None)

    # 10Y-2Y from Treasury
    try:
        rows, prov = providers.ust_yields()
        rows = [r for r in rows if r["d"] <= as_of.isoformat() and r.get("y10") and r.get("y2")]
        last = rows[-1]
        prev = rows[-6] if len(rows) > 6 else None
        add("T10Y2Y", "10年－2年曲線", (last["y10"] - last["y2"]) * 100, "bp", "",
            prov["url"], "ust", last["d"],
            (prev["y10"] - prev["y2"]) * 100 if prev else None,
            ((last["y10"] - last["y2"]) - (prev["y10"] - prev["y2"])) * 100 if prev else None)
    except Exception as e:  # noqa: BLE001
        add("T10Y2Y", "10年－2年曲線", None, "bp", f"取得失敗：{type(e).__name__}", "", "-", None)
    return items


# --------------------------------------------------------------------------- #
# Taiwan block
# --------------------------------------------------------------------------- #
def build_taiwan(as_of, markets_by_key):
    tw = {"available": False, "as_of": as_of.isoformat(), "warnings": []}
    # sector indices: need previous week date
    prev_day = as_of - timedelta(days=7)
    cur = prev = None
    try:
        cur, prov = providers.twse_index_all(as_of.isoformat())
        tw["sector_source"] = prov["url"]
    except Exception as e:  # noqa: BLE001
        tw["warnings"].append(f"類股指數取得失敗：{type(e).__name__}")
    if cur:
        for back in (7, 8, 6, 9):
            try:
                prev, _ = providers.twse_index_all((as_of - timedelta(days=back)).isoformat())
                break
            except Exception:  # noqa: BLE001
                prev = None
        rows = []
        for name, v in cur["sectors"].items():
            if name in ("發行量加權股價指數", "寶島股價指數", "臺灣50指數"):
                pass
            p = (prev or {}).get("sectors", {}).get(name) if prev else None
            chg = (v["c"] / p["c"] - 1) * 100 if (p and p.get("c") and v.get("c")) else None
            if chg is None and v.get("pct") is not None:
                chg = v["pct"]
            rows.append({"name": name, "close": v["c"], "chg_pct": chg})
        rows.sort(key=lambda r: (r["chg_pct"] is None, -(r["chg_pct"] or 0)))
        tw.update({"available": True, "sector_prev_date": prev["date"] if prev else None,
                   "sectors": rows,
                   "sector_up": sum(1 for r in rows if (r["chg_pct"] or 0) > 0),
                   "sector_down": sum(1 for r in rows if (r["chg_pct"] or 0) < 0)})
    # institutional
    try:
        inst, prov = providers.twse_institutional(as_of.isoformat())
        tw["institutional"] = inst
        tw["institutional_url"] = prov["url"]
    except Exception as e:  # noqa: BLE001
        tw["warnings"].append(f"三大法人取得失敗：{type(e).__name__}")
    # margin
    try:
        mg, prov = providers.twse_margin(as_of.isoformat())
        tw["margin"] = mg
        tw["margin_url"] = prov["url"]
    except Exception as e:  # noqa: BLE001
        tw["warnings"].append(f"融資融券取得失敗：{type(e).__name__}")
    # TX after-hours
    try:
        tx, prov = providers.taifex_tx()
        tw["tx_night"] = tx
        tw["tx_url"] = prov["url"]
    except Exception as e:  # noqa: BLE001
        tw["warnings"].append(f"台指期夜盤取得失敗：{type(e).__name__}")
    return tw


def compute_correlations(markets, weeks=26):
    keys = ["TAIEX", "SOX", "KOSPI", "N225", "IXIC", "DJIA", "HSI", "SHCOMP",
            "DXY", "USDJPY", "GOLD", "BRENT"]
    by_key = {m["key"]: m for m in markets}
    rets, names = {}, {}
    for k in keys:
        m = by_key.get(k)
        if not m or not m.get("weekly_tail"):
            continue
        tail = m["weekly_tail"][-(weeks + 1):]
        r = {}
        for a, b in zip(tail, tail[1:]):
            if a["c"] and b["c"]:
                r[b["week"]] = b["c"] / a["c"] - 1
        if len(r) >= weeks * 0.6:
            rets[k] = r
            names[k] = m["name"]
    ks = [k for k in keys if k in rets]
    if len(ks) < 3:
        return {}
    matrix = []
    for i, a in enumerate(ks):
        row = []
        for j, b in enumerate(ks):
            common = [w for w in rets[a] if w in rets[b]][-weeks:]
            if len(common) < 10:
                row.append(None)
                continue
            xs = [rets[a][w] for w in common]
            ys = [rets[b][w] for w in common]
            mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
            cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
            vx = sum((x - mx) ** 2 for x in xs)
            vy = sum((y - my) ** 2 for y in ys)
            row.append(cov / (vx * vy) ** 0.5 if vx and vy else None)
        matrix.append(row)
    return {"keys": ks, "names": [names[k] for k in ks], "matrix": matrix,
            "weeks": weeks}


# --------------------------------------------------------------------------- #
# Main build
# --------------------------------------------------------------------------- #
def build(as_of=None, narrative=None, out_dir="runs", fetch_extra=True):
    now = datetime.now(timezone.utc)
    errors = []
    per_market = {}
    universe = MARKETS + (EXTRA if fetch_extra else [])

    def _one(mk):
        bars, prov, attempts = _fetch_chain(mk["chain"], as_of)
        if bars is None:
            return mk["key"], {"key": mk["key"], "name": mk["name"],
                               "group": mk["group"], "status": "FETCH_FAILED",
                               "attempts": attempts}, attempts
        rec = compute_market(mk, bars, as_of or date.today())
        rec["provider"] = prov.get("provider")
        rec["source_url"] = prov.get("url")
        rec["attempts"] = attempts
        rec["symbol_meta"] = prov.get("meta")
        return mk["key"], rec, attempts

    with ThreadPoolExecutor(max_workers=8) as ex:
        for key, rec, attempts in ex.map(_one, universe):
            per_market[key] = rec
            if rec.get("status") == "FETCH_FAILED":
                errors.append({"market": key,
                               "error": attempts[-1]["error"] if attempts else "unknown"})

    # as-of: latest date across the report markets
    dates = [m.get("as_of") for k, m in per_market.items()
             if k in [x["key"] for x in MARKETS] and m.get("as_of")]
    data_as_of = max(dates) if dates else (as_of.isoformat() if as_of else date.today().isoformat())
    # Report Date = 該資料週的週六發佈日（SOP：週六 08:00 台北出稿）
    _d = parse_date(data_as_of)
    report_date = (_d + timedelta(days=(5 - _d.weekday()) % 7)).isoformat()
    if _d.weekday() == 5:
        report_date = _d.isoformat()

    monthly = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        def _m(key):
            try:
                return compute_monthly(key, parse_date(data_as_of))
            except Exception as e:  # noqa: BLE001
                return {"key": key, "error": f"{type(e).__name__}: {e}"}
        for m in ex.map(_m, list(MONTHLY_SYMBOL)):
            monthly.append(m)
            if m.get("error"):
                errors.append({"monthly": m["key"], "error": m["error"]})

    # bias vs monthly MA240 uses latest weekly close
    for m in monthly:
        mk = per_market.get(m["key"]) or {}
        m["latest_close"] = mk.get("close")
        m["latest_close_date"] = mk.get("as_of")
        for n in (36, 60, 120, 240):
            ma = (m.get("ma") or {}).get(f"ma{n}")
            m[f"bias{n}"] = ((m["latest_close"] / ma - 1) * 100
                             if (ma and m.get("latest_close")) else None)

    for m in monthly:
        m["name"] = next((x["name"] for x in MARKETS if x["key"] == m["key"]), m["key"])

    liquidity = build_liquidity(parse_date(data_as_of))
    taiwan = build_taiwan(parse_date(data_as_of), per_market)

    week = iso_week(parse_date(data_as_of))
    snap_hash = hashlib.sha256(
        json.dumps([data_as_of, report_date, {k: (v.get("close"), v.get("as_of"))
                                              for k, v in sorted(per_market.items())}]
                   ).encode()).hexdigest()[:8]
    snapshot_id = f"{now.strftime('%Y%m%dT%H%M%SZ')}-{snap_hash}-weekly"

    core = []
    for key in CORE_SIX:
        m = per_market.get(key, {})
        core.append({"key": key, "name": m.get("name", key),
                     "close": m.get("close"), "as_of": m.get("as_of"),
                     "week_chg_pct": m.get("week_chg_pct"),
                     "wma20": (m.get("wma") or {}).get("wma20"),
                     "wma20_trend": (m.get("wma") or {}).get("wma20_trend"),
                     "wma20_pos": (m.get("wma") or {}).get("wma20_pos"),
                     "wma60": (m.get("wma") or {}).get("wma60"),
                     "wma60_trend": (m.get("wma") or {}).get("wma60_trend"),
                     "wma60_pos": (m.get("wma") or {}).get("wma60_pos"),
                     "dif": (m.get("macd") or {}).get("dif"),
                     "dif_dir": (m.get("macd") or {}).get("dif_dir"),
                     "zero": (m.get("macd") or {}).get("zero"),
                     "hist": (m.get("macd") or {}).get("hist"),
                     "k": (m.get("kd") or {}).get("k"),
                     "k_dir": (m.get("kd") or {}).get("k_dir"),
                     "range13": m.get("range13"),
                     "drawdown_52w": m.get("drawdown_52w"),
                     "dp": m.get("dp", 0)})
    bear20 = [c["name"] for c in core
              if (c.get("drawdown_52w") or {}).get("pct") is not None
              and c["drawdown_52w"]["pct"] <= -20]

    snapshot = {
        "meta": {
            "report_date": report_date,
            "data_as_of": data_as_of,
            "last_updated": now.astimezone(TPE).strftime("%Y-%m-%d %H:%M"),
            "last_updated_tz": "Asia/Taipei",
            "report_week": week,
            "report_id": f"imw-v3-{week}",
            "snapshot_id": snapshot_id,
            "run_id": f"run-{now.strftime('%Y%m%dT%H%M%SZ')}-{snap_hash}",
            "engine_version": ENGINE_VERSION,
            "fetch_timestamp_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "status": "PARTIAL_SUCCESS" if errors else "OK",
            "errors": errors,
        },
        "markets": [per_market[m["key"]] for m in MARKETS if m["key"] in per_market],
        "extra": [per_market[m["key"]] for m in EXTRA if m["key"] in per_market],
        "monthly": monthly,
        "core": core,
        "bear20": bear20,
        "correlations": compute_correlations([per_market[m["key"]] for m in MARKETS
                                              if m["key"] in per_market]),
        "liquidity": liquidity,
        "taiwan": taiwan,
        "narrative": narrative or {},
    }
    return snapshot
