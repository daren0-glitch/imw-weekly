"""Export one snapshot to MD / CSV / XLSX / JSON / ZIP (SOP section 12)."""
from __future__ import annotations

import csv
import io
import json
import os
import re
import zipfile

from .util import fnum


def _v(m, key="close"):
    if m.get("kind") == "yield":
        return m.get("value")
    return m.get(key)


def write_json(snap, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=1, default=str)
    return path


def write_csv(snap, path):
    cols = ["market", "group", "as_of", "close", "value", "value_unit",
            "week_chg_pct", "week_chg_bp", "wma5", "wma10", "wma20", "wma60",
            "wma20_trend", "wma60_trend", "dif", "dea", "hist", "dif_dir",
            "hist_dir", "k", "d", "k_dir", "regime", "range13_low",
            "range13_high", "drawdown_52w_pct", "quality", "provider",
            "bar_count_daily", "bar_count_weekly", "history_start", "note"]
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for m in snap["markets"] + snap.get("extra", []):
            if m.get("status") == "FETCH_FAILED":
                w.writerow([m["name"], m.get("group")] + ["FETCH_FAILED"] + [""] * (len(cols) - 3))
                continue
            macd = m.get("macd") or {}
            kd = m.get("kd") or {}
            wma = m.get("wma") or {}
            r13 = m.get("range13") or {}
            dd = (m.get("drawdown_52w") or {}).get("pct")
            w.writerow([
                m.get("name"), m.get("group"), m.get("as_of"), m.get("close"),
                m.get("value"), m.get("value_unit"), m.get("week_chg_pct"),
                m.get("week_chg_bp"), wma.get("wma5"), wma.get("wma10"),
                wma.get("wma20"), wma.get("wma60"), wma.get("wma20_trend"),
                wma.get("wma60_trend"), macd.get("dif"), macd.get("dea"),
                macd.get("hist"), macd.get("dif_dir"), macd.get("hist_dir"),
                kd.get("k"), kd.get("d"), kd.get("k_dir"), m.get("regime"),
                r13.get("low"), r13.get("high"),
                round(dd, 2) if dd is not None else "",
                m.get("quality"), m.get("provider"), m.get("bar_count_daily"),
                m.get("bar_count_weekly"), m.get("history_start"), m.get("note"),
            ])
    return path


def write_xlsx(snap, path):
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
    except Exception:
        return None
    wb = Workbook()
    head_fill = PatternFill("solid", fgColor="0F2350")
    head_font = Font(color="FFFFFF", bold=True)

    def sheet(ws, header, rows, widths=None):
        ws.append(header)
        for c in ws[1]:
            c.fill, c.font = head_fill, head_font
            c.alignment = Alignment(horizontal="center")
        for r in rows:
            ws.append(r)
        ws.freeze_panes = "A2"
        for i, wd in enumerate(widths or [], start=1):
            ws.column_dimensions[chr(64 + i)].width = wd

    ws = wb.active
    ws.title = "Overview"
    rows = []
    for m in snap["markets"]:
        if m.get("status") == "FETCH_FAILED":
            rows.append([m["name"], "FETCH_FAILED"])
            continue
        macd = m.get("macd") or {}
        kd = m.get("kd") or {}
        rows.append([m["name"], m.get("as_of"), m.get("value"),
                     m.get("value_unit") or "", m.get("week_chg_pct"),
                     m.get("week_chg_bp"), kd.get("k"), kd.get("k_dir"),
                     macd.get("dif"), macd.get("dif_dir"), m.get("regime"),
                     m.get("note")])
    sheet(ws, ["市場", "實際截至", "收盤/水準", "單位", "週變動%", "週變動bp",
               "週KD K", "K方向", "週DIF", "DIF方向", "中長線位置", "一句話小結"],
          rows, [16, 12, 12, 8, 10, 10, 8, 8, 10, 10, 12, 60])

    ws2 = wb.create_sheet("Weekly Indicators")
    rows2 = []
    for m in snap["markets"]:
        wma = m.get("wma") or {}
        macd = m.get("macd") or {}
        kd = m.get("kd") or {}
        r13 = m.get("range13") or {}
        rows2.append([m["name"], m.get("as_of"), m.get("close"),
                      wma.get("wma5"), wma.get("wma10"), wma.get("wma20"),
                      wma.get("wma60"), wma.get("wma20_trend"), wma.get("wma60_trend"),
                      macd.get("dif"), macd.get("dea"), macd.get("hist"),
                      macd.get("dif_dir"), macd.get("hist_dir"),
                      kd.get("k"), kd.get("d"), kd.get("k_dir"),
                      r13.get("low"), r13.get("high"), m.get("quality")])
    sheet(ws2, ["市場", "截至", "收盤", "WMA5", "WMA10", "WMA20", "WMA60",
                "WMA20斜率", "WMA60斜率", "DIF", "Signal", "Histogram",
                "DIF方向", "Hist方向", "KD K", "KD D", "K方向", "13週低", "13週高", "品質"],
          rows2, [16, 12, 12, 12, 12, 12, 12, 10, 10, 10, 10, 12, 10, 14, 8, 8, 8, 12, 12, 10])

    ws3 = wb.create_sheet("Monthly")
    rows3 = []
    for m in snap["monthly"]:
        if m.get("error"):
            rows3.append([m["key"], "ERROR", m["error"]])
            continue
        ma = m.get("ma") or {}
        rows3.append([m.get("name"), m.get("completed_months"),
                      m.get("last_completed_month"), m.get("last_completed_close"),
                      m.get("dif"), m.get("dif_dir"), m.get("dif_bp"),
                      m.get("hist"), m.get("current_month") or "-",
                      m.get("current_dif"), m.get("current_hist"),
                      ma.get("ma36"), ma.get("ma60"), ma.get("ma120"), ma.get("ma240")])
    sheet(ws3, ["市場", "完整月數", "最後完成月", "完成月收盤", "月DIF", "DIF方向",
                "距零軸bp", "月Histogram", "當月", "當月DIF(暫)", "當月Hist(暫)",
                "MA36", "MA60", "MA120", "MA240"], rows3,
          [12, 10, 12, 12, 12, 8, 10, 12, 10, 12, 12, 12, 12, 12, 12])

    ws4 = wb.create_sheet("Liquidity")
    rows4 = [[i["name"], i.get("as_of"), i.get("value"), i.get("unit"),
              i.get("delta"), i.get("provider"), i.get("note")] for i in snap["liquidity"]]
    sheet(ws4, ["指標", "截至", "最新", "單位", "變動", "來源", "備註"], rows4,
          [24, 12, 12, 18, 10, 10, 40])

    ws5 = wb.create_sheet("Sources")
    rows5 = []
    for m in snap["markets"] + snap.get("extra", []):
        rows5.append([m.get("name"), m.get("as_of"), m.get("provider"),
                      m.get("source_url"), m.get("bar_count_daily"),
                      m.get("bar_count_weekly"), m.get("history_start"),
                      m.get("quality"),
                      "；".join(f'{a["provider"]}:{a.get("error", "ok")}' for a in (m.get("attempts") or []))])
    sheet(ws5, ["市場", "截至", "Provider", "來源URL", "日筆數", "週筆數",
                "歷史起", "品質", "嘗試紀錄"], rows5, [16, 12, 12, 50, 10, 10, 12, 10, 60])

    ws6 = wb.create_sheet("Meta")
    for k, v in snap["meta"].items():
        ws6.append([k, json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v])
    ws6.column_dimensions["A"].width = 24
    ws6.column_dimensions["B"].width = 100

    wb.save(path)
    return path


def write_md(snap, path, base_url=""):
    meta = snap["meta"]
    L = []
    A = L.append
    A(f"# 國際金融市場週報｜{meta['data_as_of']}")
    A("")
    A(f"- Report Date：{meta['report_date']}")
    A(f"- Data As-of Date：{meta['data_as_of']}")
    A(f"- Last Updated：{meta['last_updated']}（{meta['last_updated_tz']}）")
    A(f"- Report ID：{meta['report_id']}")
    A(f"- Snapshot ID：{meta['snapshot_id']}")
    A(f"- 狀態：{meta['status']}")
    A("")
    nar = snap.get("narrative") or {}
    A("## 本週一句話結論")
    A("")
    A(nar.get("conclusion") or "（本期未寫入 AI 敘事，以下為規則化數據。）")
    A("")
    A("## 全球市場總覽")
    A("")
    A("| 市場 | 實際截至 | 收盤/水準 | 本週變動 | 週KD K | 週DIF | 中長線 | 小結 |")
    A("|---|---|---|---|---|---|---|---|")
    from .render import fmt_chg, fmt_val  # local import to avoid cycle at module load
    for m in snap["markets"]:
        if m.get("status") == "FETCH_FAILED":
            A(f"| {m['name']} | - | 資料暫不可用 | - | - | - | 資料不足 | - |")
            continue
        kd = m.get("kd") or {}
        macd = m.get("macd") or {}
        k = f"K={kd['k']:.0f}/{kd.get('k_dir')}" if kd.get("available") else "資料不足"
        dif = (f"{macd['dif']:+.0f}/{macd.get('dif_dir')}"
               if macd.get("dif") is not None else "資料不足")
        A(f"| {m['name']} | {m.get('as_of')} | {fmt_val(m)} | "
          f"{re.sub('<[^>]+>', '', fmt_chg(m))} | {k} | {dif} | {m.get('regime')} | {m.get('note')} |")
    A("")
    A("## 六大核心市場週線")
    A("")
    A("| 市場 | 收盤/週變動 | WMA20 | WMA60 | DIF | Histogram | 週KD K | 13週低/高 |")
    A("|---|---|---|---|---|---|---|---|")
    for c in snap["core"]:
        r13 = c.get("range13") or {}
        A(f"| {c['name']} | {fnum(c.get('close'))} | {fnum(c.get('wma20'))} | "
          f"{fnum(c.get('wma60'))} | {fnum(c.get('dif'))} | {fnum(c.get('hist'))} | "
          f"{fnum(c.get('k'))} | {fnum(r13.get('low'))}/{fnum(r13.get('high'))} |")
    A("")
    A("## 月MACD（已完成月）")
    A("")
    A("| 市場 | 完整月數 | 完成月 | DIF | 方向 | 距零軸bp | Histogram |")
    A("|---|---|---|---|---|---|---|")
    for m in snap["monthly"]:
        if m.get("error"):
            A(f"| {m['key']} | - | - | - | - | - | 未取得 |")
            continue
        A(f"| {m.get('name')} | {m.get('completed_months')} | {m.get('last_completed_month')} | "
          f"{fnum(m.get('dif'))} | {m.get('dif_dir')} | {fnum(m.get('dif_bp'))} | {fnum(m.get('hist'))} |")
    A("")
    A("## 流動性儀表")
    A("")
    A("| 指標 | 截至 | 最新 | 變動 | 備註 |")
    A("|---|---|---|---|---|")
    for it in snap["liquidity"]:
        val = "-" if it["value"] is None else fnum(it["value"]) + (it.get("unit") or "")
        delta = "-" if it.get("delta") is None else f"{it['delta']:+.0f}"
        A(f"| {it['name']} | {it.get('as_of') or '-'} | {val} | {delta} | {it.get('note') or ''} |")
    A("")
    A("## 資料來源與口徑")
    A("")
    for m in snap["markets"] + snap.get("extra", []):
        A(f"- {m.get('name')}：{m.get('provider')}／{m.get('as_of')}／"
          f"{m.get('bar_count_daily')}日 {m.get('bar_count_weekly')}週／品質 {m.get('quality')}")
    A("")
    A("週線以 ISO 週聚合；週均線為線性加權 WMA；MACD 為 EMA12/26/9（Histogram 未乘2）；"
      "KD 為 9/3/3 遞迴、K/D 起始 50；月均線為 SMA。收盤型來源不補造 OHLC。")
    A("")
    if base_url:
        A(f"線上版：{base_url}")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    return path


def write_zip(paths, path):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for p in paths:
            if p and os.path.exists(p):
                z.write(p, arcname=os.path.basename(p))
    return path
