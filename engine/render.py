"""HTML rendering for the weekly report (visual language of the IMW reference)."""
from __future__ import annotations

import html
import json

from .util import fnum

CSS = """
:root{--navy:#0f2350;--navy2:#1b3a6b;--gold:#b58a2b;--gold2:#d9b45a;
--ink:#1c2333;--muted:#6b7280;--line:#e3e7ef;--bg:#f5f7fb;--card:#fff;
--up:#c0392b;--down:#1d7a46;--warn:#b45309;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:"Noto Sans TC","PingFang TC","Microsoft JhengHei",-apple-system,"Segoe UI",Roboto,sans-serif;line-height:1.7;font-size:15px}
a{color:var(--navy2);text-decoration:none}
a:hover{text-decoration:underline}
.wrap{max-width:1180px;margin:0 auto;padding:0 18px 64px}
header.hero{background:linear-gradient(160deg,#0b1b3d 0%,#16305c 55%,#1f4278 100%);color:#fff;padding:38px 0 26px;border-bottom:4px solid var(--gold)}
header.hero .eyebrow{letter-spacing:.32em;font-size:12px;color:var(--gold2);text-transform:uppercase}
header.hero h1{margin:8px 0 6px;font-size:34px;letter-spacing:.04em;font-weight:800}
header.hero p.sub{margin:0;color:#c9d6ea;font-size:14px}
.metabar{display:flex;flex-wrap:wrap;gap:10px 26px;margin-top:18px;font-size:13px;color:#dbe6f7}
.metabar b{color:#fff;font-weight:700}
nav.toc{position:sticky;top:0;z-index:20;background:rgba(255,255,255,.96);backdrop-filter:blur(6px);border-bottom:1px solid var(--line);margin-bottom:22px}
nav.toc ul{display:flex;gap:4px;list-style:none;margin:0;padding:0 18px;max-width:1180px;margin:0 auto;overflow-x:auto}
nav.toc a{display:block;padding:12px 12px;font-size:13px;color:var(--navy);white-space:nowrap;border-bottom:2px solid transparent}
nav.toc a:hover{border-bottom-color:var(--gold);text-decoration:none}
section.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:26px 26px 18px;margin:0 0 22px;box-shadow:0 1px 2px rgba(15,35,80,.04)}
h2{font-size:23px;margin:0 0 6px;color:var(--navy);letter-spacing:.02em}
h2 .num{color:var(--gold);font-size:14px;letter-spacing:.2em;display:block;margin-bottom:2px;font-weight:600}
h3{font-size:17px;margin:22px 0 8px;color:var(--navy2);border-left:4px solid var(--gold);padding-left:10px}
h4{font-size:15px;margin:16px 0 6px;color:var(--navy2)}
p.lead{font-size:16px;background:#fbf7ec;border-left:4px solid var(--gold);padding:14px 16px;margin:12px 0 4px;border-radius:0 8px 8px 0}
.hint{color:var(--muted);font-size:12.5px;margin:6px 0 0}
table{width:100%;border-collapse:collapse;font-size:13px;margin:10px 0 6px;font-variant-numeric:tabular-nums}
.tablewrap{overflow-x:auto;border:1px solid var(--line);border-radius:10px}
.tablewrap table{margin:0}
thead th{background:var(--navy);color:#fff;font-weight:600;text-align:right;padding:9px 10px;white-space:nowrap;position:sticky;top:0}
thead th:first-child,tbody td:first-child{text-align:left}
tbody td{padding:8px 10px;border-top:1px solid var(--line);text-align:right;white-space:nowrap}
tbody tr:nth-child(even){background:#fafbfe}
tbody td.name{font-weight:600;color:var(--navy)}
tbody tr.total td{background:#f3f6fc;font-weight:700}
.up{color:var(--up)}
.down{color:var(--down)}
.flat{color:var(--muted)}
.badge{display:inline-block;padding:1px 8px;border-radius:999px;font-size:12px;font-weight:600;border:1px solid}
.b-bear{color:#a33;background:#fdf1f1;border-color:#f3cccc}
.b-bull{color:#186a3b;background:#eefaf2;border-color:#c6e9d4}
.b-mid{color:#8a6d1f;background:#fdf8e8;border-color:#f0e2b6}
.b-na{color:#666;background:#f2f3f5;border-color:#e2e4e8}
ul.pts{margin:8px 0 4px;padding-left:20px}
ul.pts li{margin:4px 0}
.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:14px}
.kpi{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:12px 0}
.kpi div{background:#f8fafd;border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.kpi span{display:block;color:var(--muted);font-size:12px}
.kpi b{font-size:19px;color:var(--navy);font-variant-numeric:tabular-nums}
.note{background:#f8fafd;border:1px dashed #cdd6e6;border-radius:10px;padding:12px 14px;font-size:13px;color:#39435a;margin:12px 0}
.dl{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}
.dl a{border:1px solid var(--navy2);border-radius:8px;padding:7px 14px;font-size:13.5px;background:#fff}
.dl a:hover{background:var(--navy);color:#fff;text-decoration:none}
footer{color:var(--muted);font-size:12px;text-align:center;padding:18px 0 0;line-height:1.9}
.err{background:#fff7ed;border-left:4px solid var(--warn);padding:10px 14px;font-size:13px;border-radius:0 8px 8px 0}
table.mini{font-size:12.5px}
@media (max-width:640px){header.hero h1{font-size:25px}section.card{padding:18px 14px 12px}h2{font-size:20px}}
@media print{nav.toc{display:none}section.card{break-inside:avoid;box-shadow:none}body{background:#fff}}
"""


def esc(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def badge(regime):
    m = {"偏多": "b-bull", "偏空": "b-bear", "整理": "b-mid"}
    cls = m.get(regime, "b-na")
    return f'<span class="badge {cls}">{esc(regime or "資料不足")}</span>'


def pct_cls(v):
    if v is None:
        return "flat"
    return "up" if v > 0 else ("down" if v < 0 else "flat")


def fmt_val(m, v=None, dp=None):
    """Value in the market's display unit (bp for yields)."""
    v = m.get("value") if v is None else v
    if v is None:
        return "-"
    dp = m.get("dp", 0) if dp is None else dp
    suffix = " bp" if m.get("kind") == "yield" else ""
    return fnum(v, dp) + suffix


def fmt_chg(m, v=None):
    """Week change: percent, basis points for yields, or 不到1% wording."""
    if m.get("kind") == "yield":
        bp = m.get("week_chg_bp") if v is None else v
        if bp is None:
            return '<span class="flat">-</span>'
        cls = pct_cls(bp)
        return f'<span class="{cls}">{bp:+.0f} bp</span>'
    v = m.get("week_chg_pct") if v is None else v
    if v is None:
        return '<span class="flat">-</span>'
    cls = pct_cls(v)
    if abs(v) < 1:
        word = "漲不到1%" if v > 0 else ("跌不到1%" if v < 0 else "持平")
        return f'<span class="{cls}">{word}</span>'
    return f'<span class="{cls}">{v:+.1f}%</span>'


def src_link(url, text="來源"):
    if not url:
        return ""
    return f'<a href="{esc(url)}" target="_blank" rel="noopener">{esc(text)}</a>'


# --------------------------------------------------------------------------- #
def render_report(snap, prev_reports=None, downloads=None):
    meta = snap["meta"]
    mkts = {m["key"]: m for m in snap["markets"]}
    extra = {m["key"]: m for m in snap.get("extra", [])}
    nar = snap.get("narrative") or {}
    out = []
    A = out.append

    A('<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">')
    A('<meta name="viewport" content="width=device-width,initial-scale=1">')
    A(f'<title>國際金融市場週報 {esc(meta["data_as_of"])}｜每週市場研究</title>')
    A('<meta name="description" content="國際金融市場週報：全球股市、總體經濟、產業與資金風險的每週研究。">')
    A(f'<style>{CSS}</style></head><body>')

    # ---------------- hero ----------------
    A('<header class="hero"><div class="wrap">')
    A('<div class="eyebrow">Global Research · 每週國際市場研究</div>')
    A('<h1>國際金融市場週報</h1>')
    A(f'<p class="sub">每週市場研究｜{esc(meta["status"])}｜科技半導體連動 · 中國與香港 · 國際資金與宏觀</p>')
    A('<div class="metabar">')
    A(f'<span>Report Date <b>{esc(meta["report_date"])}</b></span>')
    A(f'<span>Data As-of <b>{esc(meta["data_as_of"])}</b></span>')
    A(f'<span>Last Updated <b>{esc(meta["last_updated"])}（台灣時間）</b></span>')
    A(f'<span>Report ID <b>{esc(meta["report_id"])}</b></span>')
    A(f'<span>Snapshot <b>{esc(meta["snapshot_id"])}</b></span>')
    A('</div></div></header>')

    A('<nav class="toc"><ul>')
    for anchor, label in [("conclusion", "本週結論"), ("crisis", "熊市監控"),
                          ("overview", "市場總覽"), ("attention", "本週注意"),
                          ("taiwan", "台灣擴充"), ("detail", "各市場明細"),
                          ("cross", "市場聯動"), ("next", "下週觀察"),
                          ("sources", "資料來源")]:
        A(f'<a href="#{anchor}">{label}</a>')
    A('</ul></nav>')

    A('<div class="wrap">')

    # ---------------- 1. conclusion ----------------
    A('<section class="card" id="conclusion"><h2><span class="num">01</span>本週一句話結論</h2>')
    conclusion = nar.get("conclusion") or _auto_conclusion(snap)
    A(f'<p class="lead">{esc(conclusion)}</p>')
    risk = nar.get("risk_temperature") or _auto_risk(snap)
    A(f'<h3>全球風險溫度</h3><p>{esc(risk)}</p>')
    if nar.get("conclusion_source"):
        A(f'<p class="hint">敘事來源：{esc(nar["conclusion_source"])}</p>')
    # KPI strip
    A('<div class="kpi">')
    for key, label in [("TAIEX", "台灣加權"), ("IXIC", "Nasdaq 綜合"),
                       ("SOX", "費城半導體"), ("VIX", "VIX")]:
        m = mkts.get(key) or extra.get(key)
        if not m:
            continue
        A(f'<div><span>{esc(label)}</span><b>{fmt_val(m)}</b>{fmt_chg(m)}</div>')
    A('</div></section>')

    # ---------------- 2. crisis ----------------
    A('<section class="card" id="crisis"><h2><span class="num">02</span>全球熊市與金融危機監控</h2>')
    A('<p class="hint">事實、技術訊號、風險推論分開陳述。以下同一截止日計算；月線另標示未收盤。</p>')
    phase = nar.get("phase") or _auto_phase(snap)
    A(f'<h3>階段與本週立場</h3><p>{phase}</p>')

    A('<h3>六大市場週線對照</h3><div class="tablewrap"><table><thead><tr>'
      '<th>市場</th><th>收盤／週變動</th><th>WMA20／位置／斜率</th><th>WMA60／位置／斜率</th>'
      '<th>DIF／零軸／方向</th><th>Histogram</th><th>週KD K</th><th>13週支撐／壓力</th></tr></thead><tbody>')
    for c in snap["core"]:
        m = mkts.get(c["key"], c)
        r13 = c.get("range13") or {}
        k_txt = (f"K={c['k']:.0f}／{'↑' if c.get('k_dir') == '上升' else '↓'}{c.get('k_dir')}"
                 if c.get("k") is not None else "資料不足")
        dif_txt = (f"{c['dif']:.0f}／{c.get('zero', '')}／{'↑' if c.get('dif_dir') == '上升' else '↓'}{c.get('dif_dir')}"
                   if c.get("dif") is not None else "資料不足")
        A('<tr>'
          f'<td class="name">{esc(c["name"])}</td>'
          f'<td>{fmt_val(m, c.get("close"), c.get("dp", 0))}／{fmt_chg(m)}</td>'
          f'<td>{fnum(c.get("wma20"))}／{esc(c.get("wma20_pos") or "-")}／{esc((c.get("wma20_trend") or "-"))}</td>'
          f'<td>{fnum(c.get("wma60"))}／{esc(c.get("wma60_pos") or "-")}／{esc((c.get("wma60_trend") or "-"))}</td>'
          f'<td>{esc(dif_txt)}</td>'
          f'<td>{fnum(c.get("hist"))}</td>'
          f'<td>{esc(k_txt)}</td>'
          f'<td>{fnum(r13.get("low"))}／{fnum(r13.get("high"))}</td>'
          '</tr>')
    A('</tbody></table></div>')
    if nar.get("leading"):
        A(f'<p>{nar["leading"]}</p>')
    else:
        A(f'<p>{_auto_leading(snap)}</p>')

    # monthly MACD
    A('<h3>月MACD：已確認與暫時讀數</h3><div class="tablewrap"><table><thead><tr>'
      '<th>市場</th><th>完整月數</th><th>上月DIF／方向／距零軸</th><th>上月Histogram</th>'
      '<th>當月DIF暫時讀數</th><th>當月Histogram暫時讀數</th></tr></thead><tbody>')
    for m in snap["monthly"]:
        if m.get("error"):
            A(f'<tr><td class="name">{esc(m["key"])}</td><td colspan="5">本期未取得月線資料：{esc(m["error"])}</td></tr>')
            continue
        cur = m.get("current_month")
        dif_cell = (f"{fnum(m.get('dif'))}／{esc(m.get('dif_dir'))}／{esc(m.get('zero'))}"
                    f"；距零軸 {fnum(m.get('dif_bp'))}bp")
        cur_cell = (f"{fnum(m.get('current_dif'))}（{esc(cur)} 未收盤）" if cur else "—")
        cur_h = (fnum(m.get("current_hist")) if cur else "—")
        A('<tr>'
          f'<td class="name">{esc(m.get("name", m["key"]))}</td>'
          f'<td>{fnum(m.get("completed_months"))}</td>'
          f'<td>{dif_cell}</td>'
          f'<td>{fnum(m.get("hist"))}</td>'
          f'<td>{cur_cell}</td><td>{cur_h}</td></tr>')
    A('</tbody></table></div>')
    A('<p class="hint">MACD 沿用 EMA12／26／9，Histogram＝DIF−Signal（未乘2）；距零軸以 DIF÷當月收盤×10000 轉 bp，'
      '不可與原始點數混讀。當月未收盤只列暫時讀數。</p>')

    # long monthly MAs
    A('<h3>長期月均線：10年與20年監控</h3><div class="tablewrap"><table class="mini"><thead><tr>'
      '<th>市場</th><th>月均線</th><th>數值</th><th>每月斜率</th><th>現價乖離</th><th>完整月數</th><th>狀態</th></tr></thead><tbody>')
    for m in snap["monthly"]:
        if m.get("error"):
            continue
        for n in (36, 60, 120, 240):
            ma = (m.get("ma") or {}).get(f"ma{n}")
            sl = (m.get("ma") or {}).get(f"ma{n}_slope")
            bias = m.get(f"bias{n}")
            A('<tr>'
              f'<td class="name">{esc(m.get("name"))}</td><td>MA{n}</td>'
              f'<td>{fnum(ma)}</td>'
              f'<td>{("升 " if (sl or 0) > 0 else "降 ") + fnum(abs(sl) if sl is not None else None)}</td>'
              f'<td>{("%+.0f%%" % bias) if bias is not None else "-"}</td>'
              f'<td>{fnum(m.get("completed_months"))}</td>'
              f'<td>{esc(m.get("last_completed_month") or "")} 收盤固定參考</td></tr>')
    A('</tbody></table></div>')
    A('<p class="hint">月均線為已完成月收盤的簡單平均（SMA），與週線沿用的線性加權 WMA 是不同口徑；'
      '現價乖離＝最新週收盤÷固定月均線−1，分子分母日期不同。</p>')

    if nar.get("history_2000_2008"):
        A('<h3>2000／2008：比較訊號，不套用結局</h3>')
        A(f'<p>{nar["history_2000_2008"]}</p>')

    # liquidity
    A('<h3>金融危機與流動性儀表</h3><div class="tablewrap"><table><thead><tr>'
      '<th>指標</th><th>實際截至</th><th>最新</th><th>較前期變動</th><th>來源</th></tr></thead><tbody>')
    for it in snap["liquidity"]:
        val = "-" if it["value"] is None else fnum(it["value"], 0)
        unit = it.get("unit") or ""
        if it["value"] is None:
            delta = f'<span class="flat">{esc(it.get("note") or "資料不足")}</span>'
        elif it.get("delta") is None:
            delta = '<span class="flat">資料不足</span>'
        else:
            d = it["delta"]
            delta = f'<span class="{pct_cls(d)}">{d:+.0f}{unit}</span>'
        A(f'<tr><td class="name">{esc(it["name"])}</td><td>{esc(it.get("as_of") or "-")}</td>'
          f'<td>{val}{unit}</td><td>{delta}</td><td>{src_link(it.get("url"))}</td></tr>')
    A('</tbody></table></div>')
    A('<p class="hint">VIX 是股票避險成本；OAS 是相對國債的信用補償，不是公債殖利率；'
      'STLFSI／NFCI 以零為歷史平均（本表乘100顯示）。SOFR 與 IORB 應同日比較。</p>')

    if nar.get("bank_note"):
        A(f'<h3>銀行與非銀行</h3><p>{nar["bank_note"]}</p>')

    A('<h3>資金流向與四類情境</h3>')
    if nar.get("flows"):
        A(f'<p>{nar["flows"]}</p>')
    scen = nar.get("scenarios") or {}
    A('<ul class="pts">')
    for label, default in [("防守", "若週收再失13週低點且 OAS／金融壓力同步擴大，提高風險評級。"),
                           ("等待反彈", "以低點不再下移、週DIF改善與廣度擴散為修復證據。"),
                           ("反彈遇壓", "週均線仍下彎時，反彈收不回 WMA20／WMA60 視為壓力測試。"),
                           ("風險解除", "需多週站回關鍵週均線、月DIF停止惡化、信用與資金成本改善。")]:
        A(f'<li><b>{label}：</b>{esc(scen.get(label) or default)}</li>')
    A('</ul>')
    if nar.get("pattern"):
        A(f'<h3>型態與底部追蹤</h3><p>{nar["pattern"]}</p>')
    A('</section>')

    # ---------------- 3. overview ----------------
    A('<section class="card" id="overview"><h2><span class="num">03</span>全球市場總覽</h2>')
    A('<p class="hint">總表不放 Granville／狀態標籤，不以 Histogram 取代 DIF；箭頭與分類以未四捨五入值判定。</p>')
    groups = {"A": "A｜科技半導體連動組", "B": "B｜中國與香港市場組", "C": "C｜國際資金與宏觀組"}
    for g, title in groups.items():
        A(f'<h3>{title}</h3><div class="tablewrap"><table><thead><tr>'
          '<th>市場</th><th>實際截至</th><th>收盤／水準</th><th>本週變動</th>'
          '<th>週KD K數值及方向</th><th>週 MACD DIF 數值／方向</th><th>中長線位置</th><th>一句話小結</th>'
          '</tr></thead><tbody>')
        for m in snap["markets"]:
            if m.get("group") != g:
                continue
            if m.get("status") == "FETCH_FAILED":
                A(f'<tr><td class="name">{esc(m["name"])}</td><td colspan="7">資料暫不可用（本期取數失敗）</td></tr>')
                continue
            kd = m.get("kd") or {}
            macd = m.get("macd") or {}
            k_txt = (f"K={kd['k']:.0f}／{'↑' if kd.get('k_dir') == '上升' else '↓'}{kd.get('k_dir')}"
                     if kd.get("available") else "資料不足")
            if macd.get("dif") is None:
                dif_txt = "資料不足"
            elif m.get("kind") == "yield":
                dif_txt = f"{macd.get('dif_bp', 0):+.0f}bp／{macd.get('dif_dir')}"
            else:
                dif_txt = f"{macd['dif']:+.0f}／{macd.get('dif_dir')}"
            A('<tr>'
              f'<td class="name">{esc(m["name"])}</td>'
              f'<td>{esc(m.get("as_of") or "-")}</td>'
              f'<td>{fmt_val(m)}</td>'
              f'<td>{fmt_chg(m)}</td>'
              f'<td>{esc(k_txt)}</td>'
              f'<td>{esc(dif_txt)}</td>'
              f'<td>{badge(m.get("regime"))}</td>'
              f'<td style="text-align:left;white-space:normal;min-width:220px">{esc(m.get("note") or "")}</td>'
              '</tr>')
        A('</tbody></table></div>')
    A('</section>')

    # ---------------- 4. attention ----------------
    A('<section class="card" id="attention"><h2><span class="num">04</span>本週特別注意</h2>')
    movers = [m for m in snap["markets"]
              if m.get("week_chg_pct") is not None and abs(m["week_chg_pct"]) >= 5]
    movers.sort(key=lambda m: -abs(m["week_chg_pct"]))
    if nar.get("special"):
        A(f'<p>{nar["special"]}</p>')
    if movers:
        A('<ul class="pts">')
        for m in movers:
            A(f'<li><b>{esc(m["name"])}</b> 本週 {fmt_chg(m)}（截至 {esc(m.get("as_of"))}）'
              f'，週收 {fmt_val(m)}，{esc(m.get("note") or "")}</li>')
        A('</ul>')
    else:
        A('<p>本期無單週變動超過 5% 的市場。</p>')
    A('</section>')

    # ---------------- 5. Taiwan ----------------
    tw = snap.get("taiwan") or {}
    A('<section class="card" id="taiwan"><h2><span class="num">05</span>台灣擴充分析</h2>')
    A('<h3>加權與櫃買：權值股與中小型股對照</h3><ul class="pts">')
    for key in ("TAIEX", "TPEX"):
        m = mkts.get(key)
        if not m or m.get("status") == "FETCH_FAILED":
            continue
        A(f'<li><b>{esc(m["name"])}：</b>{esc(m.get("note") or "")} '
          f'開 {fmt_val(m, m.get("week_open"))}／高 {fmt_val(m, m.get("week_high"))}／'
          f'低 {fmt_val(m, m.get("week_low"))}／收 {fmt_val(m)}；'
          f'本週 {fmt_chg(m)}。</li>')
    A('</ul>')
    if tw.get("sectors"):
        A('<h3>台灣板塊</h3>')
        rows = [r for r in tw["sectors"] if r.get("chg_pct") is not None]
        up = [r for r in rows if r["chg_pct"] > 0]
        down = [r for r in rows if r["chg_pct"] < 0]
        A(f'<p>取得 {len(tw["sectors"])} 個官方類指數，{len(up)} 個上漲、{len(down)} 個下跌；'
          f'類指數可能重疊，不是個股家數。比較日 {esc(tw.get("sector_prev_date") or "前一交易日")}→'
          f'{esc(tw.get("as_of"))}。</p>')
        A('<div class="grid2"><div><h4>相對領先</h4><ul class="pts">')
        for r in sorted(up, key=lambda x: -x["chg_pct"])[:5]:
            A(f'<li>{esc(r["name"])} {r["chg_pct"]:+.1f}%</li>')
        A('</ul></div><div><h4>相對落後</h4><ul class="pts">')
        for r in sorted(down, key=lambda x: x["chg_pct"])[:5]:
            A(f'<li>{esc(r["name"])} {r["chg_pct"]:+.1f}%</li>')
        A('</ul></div></div>')
    mg = tw.get("margin") or {}
    A('<h3>台灣融資融券</h3><ul class="pts">')
    mu = mg.get("margin_units") or {}
    su = mg.get("short_units") or {}
    mv = mg.get("margin_value") or {}
    if mu.get("today") is not None:
        A(f'<li>融資(交易單位)餘額 {fnum(mu["today"])}，較前日 {fnum((mu["today"] or 0) - (mu.get("prev") or 0))}。</li>')
    if su.get("today") is not None:
        A(f'<li>融券(交易單位)餘額 {fnum(su["today"])}，較前日 {fnum((su["today"] or 0) - (su.get("prev") or 0))}。</li>')
    if mv.get("today") is not None:
        A(f'<li>融資金額餘額約 {mv["today"] / 100000:.0f} 億元（仟元原值 {fnum(mv["today"])}），'
          f'較前日 {(mv["today"] - (mv.get("prev") or mv["today"])) / 100000:+.0f} 億元。</li>')
    A('</ul><p class="hint">維持率未取得，不把餘額下降直接寫成強制平倉；金額僅作槓桿風險觀察。'
      f'{src_link(tw.get("margin_url"))}</p>')

    inst = tw.get("institutional") or {}
    if inst.get("rows"):
        A('<h3>三大法人買賣</h3><div class="tablewrap"><table><thead><tr>'
          '<th>單位</th><th>買進(億)</th><th>賣出(億)</th><th>買賣差額(億)</th></tr></thead><tbody>')
        for r in inst["rows"]:
            A(f'<tr><td class="name">{esc(r["name"])}</td>'
              f'<td>{fnum((r.get("buy") or 0) / 1e8, 1)}</td>'
              f'<td>{fnum((r.get("sell") or 0) / 1e8, 1)}</td>'
              f'<td class="{pct_cls(r.get("net"))}">{fnum((r.get("net") or 0) / 1e8, 1)}</td></tr>')
        A(f'</tbody></table></div><p class="hint">{src_link(tw.get("institutional_url"))} '
          f'日流量，與週流量分開解讀。</p>')

    tsm = extra.get("TSM")
    if tsm:
        A('<h3>台美科技連動與台指期夜盤</h3>')
        A(f'<p>台積電 ADR：截至 {esc(tsm.get("as_of"))}，本週 {fmt_chg(tsm)}，收 {fmt_val(tsm)}。'
          'ADR 與台股收盤時間、幣別不同，不直接相減為溢價。</p>')
    tx = tw.get("tx_night")
    if tx:
        A(f'<p><b>TX {esc(tx.get("month"))}</b>｜{esc(tx.get("window") or "最近已完成夜盤")}；'
          f'開 {fnum(tx.get("open"))}／高 {fnum(tx.get("high"))}／低 {fnum(tx.get("low"))}／'
          f'收 {fnum(tx.get("close"))}；較參考價變動 {fnum(tx.get("change"))}點'
          f'（{tx.get("change_pct"):+.2f}%）。{src_link(tw.get("tx_url"), "TAIFEX")}</p>')
        A('<p class="hint">夜盤為獨立補充，不混入現貨週線；官方交易歸屬日通常為次一交易日，'
          '與實際成交時段分列。公開表格未提供之成交量欄位不補造。</p>')
    if tw.get("warnings"):
        A('<div class="err">' + "；".join(esc(w) for w in tw["warnings"]) + '</div>')
    A('</section>')

    # ---------------- 6. detail ----------------
    A('<section class="card" id="detail"><h2><span class="num">06</span>各市場詳細判讀</h2>')
    for g, title in groups.items():
        A(f'<h3>{title}</h3>')
        for m in snap["markets"]:
            if m.get("group") != g:
                continue
            A(_render_market_detail(m))
    if extra.get("VIX"):
        A('<h3>風險指標</h3>' + _render_market_detail(extra["VIX"]))
    A('</section>')

    # ---------------- 7. cross market ----------------
    A('<section class="card" id="cross"><h2><span class="num">07</span>市場聯動與本週新聞</h2>')
    A(_render_corr(snap))
    if nar.get("cross"):
        A(f'<p>{nar["cross"]}</p>')
    news = nar.get("news") or []
    if news:
        A('<h3>本週重要新聞</h3><ul class="pts">')
        for n in news:
            A(f'<li><b>{esc(n.get("title"))}</b>（{esc(n.get("publisher"))}，{esc(n.get("date"))}）'
              f'<br>{esc(n.get("summary"))} {src_link(n.get("url"), "原文")}</li>')
        A('</ul>')
    else:
        A('<p class="hint">本期未寫入 AI 新聞研究段落；新聞僅在有可靠來源與原文核對時列入，不以模板冒充研究。</p>')
    A('</section>')

    # ---------------- 8. next week ----------------
    A('<section class="card" id="next"><h2><span class="num">08</span>下週重要事件與確認條件</h2>')
    events = nar.get("next_events") or []
    if events:
        A('<div class="tablewrap"><table><thead><tr><th>日期（當地／台北）</th><th>事件</th><th>觀察重點</th></tr></thead><tbody>')
        for e in events:
            A(f'<tr><td class="name">{esc(e.get("when"))}</td><td style="text-align:left">{esc(e.get("event"))}</td>'
              f'<td style="text-align:left;white-space:normal">{esc(e.get("focus"))}</td></tr>')
        A('</tbody></table></div>')
    else:
        A('<p class="hint">下週事件未寫入本期快照；已公布結果不再寫成「下週將公布」，事件時間需以官方日曆核對。</p>')
    confirms = nar.get("confirmation") or []
    if confirms:
        A('<h3>確認／失效條件</h3><ul class="pts">')
        for c in confirms:
            A(f'<li>{esc(c)}</li>')
        A('</ul>')
    A('</section>')

    # ---------------- 9. sources ----------------
    A('<section class="card" id="sources"><h2><span class="num">09</span>資料來源、缺漏與計算口徑</h2>')
    A('<div class="tablewrap"><table class="mini"><thead><tr>'
      '<th>市場</th><th>實際截至</th><th>來源</th><th>日／週筆數</th><th>歷史起</th><th>品質</th><th>備註</th>'
      '</tr></thead><tbody>')
    for m in snap["markets"] + snap.get("extra", []):
        if m.get("status") == "FETCH_FAILED":
            A(f'<tr><td class="name">{esc(m["name"])}</td><td>-</td><td colspan="5">本期取數失敗，未以舊值替代</td></tr>')
            continue
        atts = [a for a in (m.get("attempts") or []) if not a.get("ok")]
        note = "；".join(f'{a["provider"]} 失敗' for a in atts)
        if m.get("partial_week"):
            note = (note + "；" if note else "") + "本週交易日不足（PARTIAL）"
        A(f'<tr><td class="name">{esc(m["name"])}</td><td>{esc(m.get("as_of"))}</td>'
          f'<td>{esc(m.get("provider"))} {src_link(m.get("source_url"), "連結")}</td>'
          f'<td>{fnum(m.get("bar_count_daily"))}／{fnum(m.get("bar_count_weekly"))}</td>'
          f'<td>{esc(m.get("history_start") or "-")}</td>'
          f'<td>{esc(m.get("quality"))}</td>'
          f'<td style="text-align:left;white-space:normal">{esc(note or "-")}</td></tr>')
    A('</tbody></table></div>')
    A('<div class="note"><b>計算口徑：</b>週線以各市場原生日資料按 ISO 年／週聚合；週漲跌＝本週末收盤÷前週末收盤−1。'
      '週均線為線性加權移動平均（LEGACY_WEIGHTED，最近一週權重最大）；週 MACD 為 EMA12／26／9，'
      'Histogram＝DIF−Signal 未乘2；週 KD 為 9／3／3 遞迴平滑、K/D 起始 50，至少 26 根真實週 OHLC 才判讀；'
      '月線 MACD 以月收盤計算，月均線為 SMA。收盤型來源不補造 OHLC。</div>')
    errs = (snap["meta"].get("errors") or [])
    if errs:
        A('<div class="err"><b>本期缺漏：</b>')
        A("；".join(esc(f'{e.get("market") or e.get("monthly")}：{e.get("error")}') for e in errs))
        A('</div>')
    A('</section>')

    # ---------------- 10. downloads ----------------
    A('<section class="card" id="download"><h2><span class="num">10</span>本期下載與歷史報告</h2>')
    dls = downloads or []
    if dls:
        A('<div class="dl">')
        for name, href in dls:
            A(f'<a href="{esc(href)}">{esc(name)}</a>')
        A('</div>')
        A('<p class="hint">同一份資料快照（Snapshot ID 相同）產出所有格式，不各格式重新取價。</p>')
    if prev_reports:
        A('<h3>歷史報告</h3><ul class="pts">')
        for label, href in prev_reports:
            A(f'<li><a href="{esc(href)}">{esc(label)}</a></li>')
        A('</ul>')
    A('</section>')

    A(f'<footer>國際金融市場週報 · {esc(meta["report_id"])} · Snapshot {esc(meta["snapshot_id"])}<br>'
      f'引擎 {esc(meta["engine_version"])}｜資料取得 {esc(meta["fetch_timestamp_utc"])}（UTC）｜'
      f'Render {esc(meta.get("render_time", ""))}<br>'
      '本報告為市場研究，不構成投資建議或下單指令。</footer>')
    A('</div></body></html>')
    return "\n".join(out)



# --------------------------------------------------------------------------- #
def _auto_conclusion(snap):
    mk = {m["key"]: m for m in snap["markets"]}
    up = sum(1 for m in snap["markets"] if (m.get("week_chg_pct") or 0) > 0)
    down = sum(1 for m in snap["markets"] if (m.get("week_chg_pct") or 0) < 0)
    bear = "、".join(snap.get("bear20") or [])
    core = snap["core"]
    above20 = sum(1 for c in core if c.get("wma20_pos") == "價上")
    txt = (f"本期 {len(snap['markets'])} 個市場中 {up} 漲 {down} 跌，六大核心市場有 {above20} 個收在20週線上。")
    if bear:
        txt += f"以52週週收高點計，跌幅逾20%的市場為 {bear}；這是技術篩選，不是官方熊市認定。"
    txt += "本段為規則生成摘要，AI 敘事尚未寫入本期快照。"
    return txt


def _auto_risk(snap):
    vix = next((x for x in snap["liquidity"] if x["key"] == "VIX"), {})
    v = vix.get("value")
    if v is None:
        return "流動性儀表部分欄位本期未取得，風險溫度以價格結構為主，無法完整交叉驗證。"
    level = "偏高" if v >= 20 else ("中性" if v >= 15 else "偏低")
    return (f"VIX 最新 {v:.1f}（{vix.get('as_of')}），避險成本{level}。"
            "股票技術弱勢與系統性金融危機是不同層級；未取得信用與融資同步證據前，不宣布危機。")


def _auto_phase(snap):
    bear = snap.get("bear20") or []
    if not bear:
        return "技術研判：六大核心市場尚未出現距52週週收高點逾20%的組合，本期不以熊市階段定調。"
    return (f"技術研判：以本次可得最近52週「週收盤」高點計，跌幅達20%的有 {'、'.join(bear)}。"
            "這是透明的技術篩選，並非跨市場通用的官方熊市認定；高點不含盤中最高價。")


def _auto_leading(snap):
    core = [c for c in snap["core"] if c.get("week_chg_pct") is not None]
    if not core:
        return "本期核心市場週變動資料不足，暫不判斷領先／落後。"
    core.sort(key=lambda c: c["week_chg_pct"])
    lag = core[:2]
    lead = core[-2:][::-1]
    return ("本週相對落後：" + "、".join(f"{c['name']} {c['week_chg_pct']:+.1f}%" for c in lag) +
            "；相對領先：" + "、".join(f"{c['name']} {c['week_chg_pct']:+.1f}%" for c in lead) +
            "。這是本週相對強弱，不直接代表長線抗跌。")


def _render_market_detail(m):
    if m.get("status") == "FETCH_FAILED":
        return (f'<h4>{esc(m["name"])}</h4><p class="err">本期未取得資料，'
                '不以舊值或替代指數冒充當期行情。</p>')
    w = m.get("wma") or {}
    macd = m.get("macd") or {}
    kd = m.get("kd") or {}
    div = m.get("divergence") or {}
    r13 = m.get("range13") or {}
    pv = m.get("price_volume") or {}
    unit = " bp" if m.get("kind") == "yield" else ""

    o = [f'<h4>{esc(m["name"])}</h4><ul class="pts">']
    if m.get("kind") == "yield":
        o.append(f'<li><b>本週：</b>截至 {esc(m.get("as_of"))}，殖利率 {fmt_val(m)}；'
                 f'本週變動 {fmt_chg(m)}。</li>')
    else:
        o.append(f'<li><b>本週與週K：</b>本週 {fmt_chg(m)}；截至 {esc(m.get("as_of"))}；'
                 f'開 {fmt_val(m, m.get("week_open"))}／高 {fmt_val(m, m.get("week_high"))}／'
                 f'低 {fmt_val(m, m.get("week_low"))}／收 {fmt_val(m)}；'
                 f'{"週收高於開盤" if (m.get("week_open") or 0) <= (m.get("close") or 0) else "週收低於開盤"}。</li>')
    if w.get("wma20") is not None:
        o.append('<li><b>週均線：</b>' + "、".join(
            f'MA{n} {fnum(w.get(f"wma{n}"))}／{esc(w.get(f"wma{n}_trend") or "-")}'
            for n in (5, 10, 20, 60)) + f'。週收位於 MA20 {esc(w.get("wma20_pos") or "-")}。</li>')
    else:
        o.append('<li><b>週均線：</b>本週資料不足，暫不判斷。</li>')
    if macd.get("dif") is not None:
        o.append(f'<li><b>週MACD：</b>DIF {macd["dif"]:+.1f}{unit}／{esc(macd.get("dif_dir"))}；'
                 f'Signal {fnum(macd.get("dea"))}；Histogram {fnum(macd.get("hist"))}／{esc(macd.get("hist_dir"))}。'
                 f'T-2／T-1／T 柱值：{" → ".join(fnum(x) for x in (macd.get("hist_tail") or []))}。</li>')
        o.append(f'<li><b>交叉與零軸：</b>{esc(macd.get("cross"))}；DIF 在{esc(macd.get("zero"))}。</li>')
    else:
        o.append('<li><b>週MACD：</b>週線樣本不足（少於60根週收盤），暫不判讀 DIF。</li>')
    if kd.get("available"):
        o.append(f'<li><b>週KD：</b>K {kd["k"]:.0f}／{esc(kd.get("k_dir"))}；D {fnum(kd.get("d"))}／{esc(kd.get("d_dir"))}；'
                 f'{esc(kd.get("cross"))}；{esc(kd.get("zone"))}。低檔不等於落底。</li>')
    else:
        o.append('<li><b>週KD：</b>缺少可用高／低價或週數不足26根，資料不足，暫不判斷。</li>')
    if div.get("available"):
        o.append(f'<li><b>背離：</b>頂背離 {div.get("top")} 次、底背離 {div.get("bottom")} 次'
                 f'（最近52週已確認事件累計）；僅為風險證據，不是買賣訊號。</li>')
        for e in (div.get("events") or [])[-2:]:
            o.append(f'<li><b>背離證據：</b>{esc(e["type"])}：{esc(e["from"])}→{esc(e["to"])}，'
                     f'價格 {fnum(e["price_from"])}→{fnum(e["price_to"])}、'
                     f'DIF {e["dif_from"]:+.1f}→{e["dif_to"]:+.1f}；{esc(e["confirmable_at"])} 才可確認。</li>')
    else:
        o.append(f'<li><b>背離：</b>{esc(div.get("reason") or "資料不足")}，本期不判讀。</li>')
    if pv.get("available") and pv.get("shrink") is not None:
        o.append(f'<li><b>價量：</b>{"本週觸發價升量縮" if pv.get("shrink") else "本週未觸發價升量縮"}；'
                 f'本週量 {fnum(pv.get("week_volume"))}，前七週均量 {fnum(pv.get("avg7"))}。</li>')
    else:
        o.append('<li><b>價量：</b>缺少可用成交量，此欄暫不判斷。</li>')
    o.append(f'<li><b>支撐／壓力：</b>最近13週（實際 {r13.get("weeks", 0)} 週）區間低點 {fnum(r13.get("low"))}／'
             f'高點 {fnum(r13.get("high"))}；為已發生區間參考，不是預測目標。</li>')
    o.append(f'<li><b>判讀：</b>{esc(m.get("note") or "")} 中長線位置：{esc(m.get("regime"))}。</li>')
    o.append(f'<li><b>資料範圍：</b>{esc(m.get("provider"))}；{fnum(m.get("bar_count_daily"))}日／'
             f'{fnum(m.get("bar_count_weekly"))}週；{esc(m.get("history_start"))}～{esc(m.get("as_of"))}；'
             f'品質 {esc(m.get("quality"))}。</li>')
    o.append('</ul>')
    return "".join(o)


def _render_corr(snap):
    corr = snap.get("correlations") or {}
    keys, matrix = corr.get("keys"), corr.get("matrix")
    if not keys or not matrix:
        return '<p class="hint">本期未計算相關係數（共同週報酬樣本不足）。</p>'
    names = corr.get("names") or keys
    head = "".join(f"<th>{esc(n)}</th>" for n in names)
    rows = []
    for i, k in enumerate(keys):
        cells = []
        for j in range(len(keys)):
            v = matrix[i][j]
            cls = "up" if (v is not None and v > 0.5) else ("down" if (v is not None and v < -0.2) else "")
            cells.append(f'<td class="{cls}">{("-" if v is None else f"{v:.2f}")}</td>')
        rows.append(f'<tr><td class="name">{esc(names[i])}</td>' + "".join(cells) + "</tr>")
    return ('<h3>最近26週週報酬相關</h3><div class="tablewrap"><table class="mini"><thead><tr><th></th>'
            + head + '</tr></thead><tbody>' + "".join(rows) + '</tbody></table></div>'
            '<p class="hint">以共同週報酬對齊、最近26週計算；歷史不足不計。相關性不代表因果。</p>')


def render_index(entries, meta):
    rows = "".join(
        f'<tr><td class="name"><a href="{esc(e["href"])}">{esc(e["label"])}</a></td>'
        f'<td>{esc(e["data_as_of"])}</td><td>{esc(e["report_date"])}</td>'
        f'<td>{esc(e.get("status", ""))}</td></tr>' for e in entries)
    return f"""<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>國際金融市場週報｜歷史報告</title><style>{CSS}</style></head><body>
<header class="hero"><div class="wrap"><div class="eyebrow">Global Research · Archive</div>
<h1>國際金融市場週報</h1><p class="sub">每週六 08:00（Asia/Taipei）自動產出並發布</p>
<div class="metabar"><span>最新一期 <b>{esc(entries[0]["label"]) if entries else "—"}</b></span>
<span>更新時間 <b>{esc(meta.get("updated", ""))}</b></span></div></div></header>
<div class="wrap"><section class="card"><h2><span class="num">ARCHIVE</span>歷史報告</h2>
<div class="tablewrap"><table><thead><tr><th>期別</th><th>資料截至</th><th>報告日</th><th>狀態</th></tr></thead>
<tbody>{rows}</tbody></table></div>
<p class="hint">每期為獨立快照；歷史報告正文保持不可變，修訂另立 revision。</p>
</section><footer>引擎 {esc(meta.get("engine_version", ""))} · 本頁自動生成</footer></div></body></html>"""
