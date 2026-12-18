# 國際金融市場週報（IMW Weekly）

每週六 08:00（Asia/Taipei）自動出稿的國際市場週報。數字全部由腳本從公開免費端點取得並計算，敘事（結論／風險推論）由編輯或 AI 每週寫入 `narrative/latest.json`；兩者結合成一份固定格式的公開 HTML 報告。

- 最新一期（固定網址）：`https://<owner>.github.io/<repo>/`
- 單期固定網址：`https://<owner>.github.io/<repo>/imw-v3-YYYY-Www/`
- 歷史封存：`https://<owner>.github.io/<repo>/archive.html`
- 機器可讀索引：`/latest.json`

## 產出結構

每次執行只取**一次**資料快照（Snapshot ID 一致），再由同一份快照產出：

| 檔案 | 內容 |
|---|---|
| `index.html` | 報告本文（深藍／金色設計系統，寬表可橫向捲動） |
| `report.md` | Markdown 全文 |
| `report.csv` | 總表（UTF-8 BOM，Excel 直開） |
| `report.xlsx` | 6 個工作表：Overview／Weekly／Monthly／Liquidity／Sources／Meta |
| `report.json` | 機器可讀摘要（不含內部重試紀錄） |
| `snapshot.json` | 完整原始快照（含每個指標的 provenance） |
| `report.zip` | 上述檔案打包 |

## 每週流程

1. GitHub Actions：`cron 0 0 * * 6`（UTC）＝ 週六 08:00 台北。
2. `python -m engine.run --out site --narrative narrative/latest.json`
3. 上傳 `site/` 為 Pages artifact → 部署；同時由機器人 commit `site/`、`runs/` 回 repo，保留歷史。
4. 單期頁面不可變（immutable），首頁 `index.html` 永遠是最新一期。

## 目錄

```
engine/
  util.py       HTTP（重試／gzip／lax SSL）、日期、數值
  providers.py  各資料源 fetcher（Yahoo/TWSE/TPEx/TAIFEX/Sina/Naver/Tencent/Cboe/UST/NYFed/FRED/Shioaji）
  calc.py       週／月聚合、WMA、MACD、KD(9,3,3)、斜率、背離、13 週區間
  universe.py   18 個市場與分組（A 科技半導體／B 中港／C 宏觀資金）
  build.py      取數、品質標記、流動性儀表、台灣擴充、相關性
  render.py     HTML 渲染（含無敘事時的規則化兜底）
  export.py     MD/CSV/XLSX/JSON/ZIP
  run.py        CLI 編排：build → export → render → site
narrative/latest.json   每週敘事（人工／AI 撰寫）
site/                   產出（由 Action 寫回）
runs/                   每次執行的機器可讀紀錄
```

## 指標口徑

- 週線：各市場原生日資料按 ISO 年／週聚合；週漲跌＝本週收盤÷前週收盤−1。
- 週均線：線性加權移動平均（LEGACY_WEIGHTED），最近一週權重最大，週期 5/10/20/60。
- 週 MACD：EMA12／26／9，Histogram＝DIF−Signal（不乘 2）。
- 週 KD：9／3／3 遞迴平滑，K/D 起始 50，至少 26 根真實週 OHLC 才判讀。
- 月線：**只保留月 MACD**（以已完成月份計算，未收盤月份另標示）。**均線一律只看週線 WMA5／10／20／60**，不計算也不顯示月 SMA／月均線乖離。
- 美債殖利率：UST 官方 par yield CSV，以 bp 呈現，週變動也用 bp；無 OHLC，故 KD 標示「資料不足」。
- 缺漏一律寫「資料不足」，不以舊值或推估值替代。

## 資料來源

Yahoo Finance（指數／期貨／匯率）、TWSE（大盤、類股、三大法人、融資融券）、TPEx（櫃買逐月）、TAIFEX（台指期含盤後）、Sina（上證／深證）、Naver（KOSPI）、Tencent（恒生／恒生科技）、Cboe（VIX）、U.S. Treasury（殖利率曲線）、NY Fed（SOFR）、FRED（HY OAS／金融壓力，選用）、永豐 Shioaji（台股／台指期備援，需 API Key，未設則靜默跳過）。

## 本機執行

```powershell
$env:PYTHONIOENCODING='utf-8'
py -3 -m engine.run --out site --as-of 2026-12-18 --narrative narrative\latest.json
```

## 免責

本報告為市場研究與資料整理，不構成投資建議、要約或下單指令。
