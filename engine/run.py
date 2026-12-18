"""CLI entry: build one weekly snapshot, export formats, render the public site.

Usage (runs on GitHub Actions or locally):
    python -m engine.run --out site
    python -m engine.run --out site --as-of 2026-12-18 --narrative narrative/latest.json
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import date, datetime, timedelta, timezone
from glob import glob

from . import build as B
from . import export as E
from . import render as R
from .util import iso_week

TPE = timezone(timedelta(hours=8))
DOWNLOADS = [("Markdown 全文", "report.md"), ("Excel", "report.xlsx"),
             ("CSV", "report.csv"), ("JSON", "report.json"),
             ("ZIP 完整下載", "report.zip"), ("原始快照", "snapshot.json")]


def load_narrative(path):
    if not path:
        return {}
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def collect_archive(site_dir):
    entries = []
    for d in sorted(glob(os.path.join(site_dir, "imw-v*")), reverse=True):
        meta_path = os.path.join(d, "meta.json")
        if not os.path.exists(meta_path):
            continue
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)
        entries.append({"label": f'{meta.get("report_week")}｜資料截至 {meta.get("data_as_of")}',
                        "href": f'{os.path.basename(d)}/index.html',
                        "data_as_of": meta.get("data_as_of", ""),
                        "report_date": meta.get("report_date", ""),
                        "status": meta.get("status", "")})
    return entries


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="site", help="published site directory")
    ap.add_argument("--as-of", default=None, help="data as-of date (YYYY-MM-DD)")
    ap.add_argument("--narrative", default="narrative/latest.json")
    ap.add_argument("--no-extra", action="store_true")
    ap.add_argument("--base-url", default="")
    args = ap.parse_args(argv)

    as_of = date.fromisoformat(args.as_of) if args.as_of else date.today()
    narrative = load_narrative(args.narrative)
    print(f"[run] build as_of={as_of} narrative={'yes' if narrative else 'no'}")
    snap = B.build(as_of=as_of, narrative=narrative, fetch_extra=not args.no_extra)
    meta = snap["meta"]

    # ---- narrative freshness guard ---------------------------------------
    # narrative/latest.json 由上層 DBW 排程每週寫入，帶 "week"（ISO 週，如 2026-W51）。
    # 若週次與本期報告不一致（例如本週數字先出、敘事尚未更新），寧可退回規則化文字，
    # 也不要把上一週的 AI 敘事貼在本週數據上。
    if narrative:
        got_week = str(narrative.get("week") or "").strip()
        if got_week and got_week != meta["report_week"]:
            print(f"[run] narrative week={got_week} != report_week={meta['report_week']} -> skipped")
            snap["narrative"] = {}
            meta["narrative_status"] = f"skipped_stale({got_week})"
        else:
            meta["narrative_status"] = "applied" if got_week else "applied_no_week"
    else:
        meta["narrative_status"] = "none"
    snap["meta"]["render_time"] = datetime.now(TPE).strftime("%Y-%m-%d %H:%M:%S")

    week = meta["report_week"]
    site = args.out
    dest = os.path.join(site, f"imw-v3-{week}")
    os.makedirs(dest, exist_ok=True)

    # ---- exports (single snapshot) --------------------------------------
    E.write_json(snap, os.path.join(dest, "snapshot.json"))
    E.write_csv(snap, os.path.join(dest, "report.csv"))
    xlsx = E.write_xlsx(snap, os.path.join(dest, "report.xlsx"))
    E.write_md(snap, os.path.join(dest, "report.md"),
               base_url=(args.base_url or "") + f"imw-v3-{week}/")
    zip_path = os.path.join(dest, "report.zip")
    E.write_zip([os.path.join(dest, n) for n in
                 ("report.md", "report.csv", "report.xlsx", "report.json", "snapshot.json")],
                zip_path)
    # report.json = the public machine-readable summary (no internal attempts)
    public = {k: v for k, v in snap.items()}
    public["markets"] = [{kk: vv for kk, vv in m.items() if kk not in ("weekly_tail", "attempts")}
                         for m in snap["markets"]]
    public["extra"] = [{kk: vv for kk, vv in m.items() if kk not in ("weekly_tail", "attempts")}
                       for m in snap.get("extra", [])]
    E.write_json(public, os.path.join(dest, "report.json"))
    with open(os.path.join(dest, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1, default=str)

    # ---- render ----------------------------------------------------------
    archive = collect_archive(site)
    downloads = [(label, href) for label, href in DOWNLOADS
                 if os.path.exists(os.path.join(dest, href))]
    prev = [(e["label"], e["href"]) for e in archive]
    self_href = f"imw-v3-{week}/index.html"
    prev_week = [(e["label"], "../" + e["href"]) for e in archive if e["href"] != self_href]
    page = R.render_report(snap, prev_reports=prev_week, downloads=downloads)
    with open(os.path.join(dest, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)

    latest_downloads = [(label, f"imw-v3-{week}/{href}") for label, href in downloads]
    root_page = R.render_report(snap, prev_reports=prev, downloads=latest_downloads)
    with open(os.path.join(site, "index.html"), "w", encoding="utf-8") as f:
        f.write(root_page)

    archive_entries = [{"label": f'{week}｜資料截至 {meta["data_as_of"]}',
                        "href": f"imw-v3-{week}/index.html",
                        "data_as_of": meta["data_as_of"],
                        "report_date": meta["report_date"], "status": meta["status"]}
                       ] + [e for e in archive if f"imw-v3-{week}" not in e["href"]]
    with open(os.path.join(site, "archive.html"), "w", encoding="utf-8") as f:
        f.write(R.render_index(archive_entries, {"updated": meta["last_updated"],
                                                 "engine_version": meta["engine_version"]}))
    with open(os.path.join(site, "latest.json"), "w", encoding="utf-8") as f:
        json.dump({"report_id": meta["report_id"], "report_week": week,
                   "report_date": meta["report_date"], "data_as_of": meta["data_as_of"],
                   "last_updated": meta["last_updated"], "status": meta["status"],
                   "url": f"imw-v3-{week}/", "snapshot_id": meta["snapshot_id"],
                   "engine_version": meta["engine_version"]}, f, ensure_ascii=False, indent=1)

    # machine-readable run record for traceability (SOP 13.1)
    os.makedirs("runs", exist_ok=True)
    rec = {"run_id": meta["run_id"], "snapshot_id": meta["snapshot_id"],
           "as_of": meta["data_as_of"], "status": meta["status"],
           "errors": meta["errors"], "xlsx": bool(xlsx),
           "generated_at": meta["fetch_timestamp_utc"]}
    with open(os.path.join("runs", f'{meta["report_id"]}.json'), "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)

    print(f"[run] done {meta['report_id']} status={meta['status']} "
          f"markets={len(snap['markets'])} errors={len(meta['errors'])} -> {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
