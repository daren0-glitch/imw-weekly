"""Market universe and provider routing (mirrors IMW SOP section 3 & 5)."""
from __future__ import annotations

# group: A 科技半導體亞洲連動 / B 中國香港 / C 國際資金宏觀
# chain: ordered provider attempts; first success wins, rest recorded as fallback
MARKETS = [
    # ---- A -----------------------------------------------------------------
    dict(key="TAIEX", name="台灣加權", group="A", kind="index", dp=0,
         chain=[("yahoo", "^TWII"), ("twse_taiex", None), ("shioaji", None)],
         monthly=True),
    dict(key="TPEX", name="台灣櫃買 TPEX", group="A", kind="index", dp=0,
         chain=[("tpex", None)], monthly=False),
    dict(key="SOX", name="費城半導體 SOX", group="A", kind="index", dp=0,
         chain=[("yahoo", "^SOX")], monthly=True),
    dict(key="KOSPI", name="韓國 KOSPI", group="A", kind="index", dp=0,
         chain=[("yahoo", "^KS11"), ("naver", "KOSPI")], monthly=True),
    dict(key="NDX", name="Nasdaq-100 NDX", group="A", kind="index", dp=0,
         chain=[("yahoo", "^NDX")], monthly=False),
    dict(key="IXIC", name="Nasdaq 綜合", group="A", kind="index", dp=0,
         chain=[("yahoo", "^IXIC")], monthly=True),
    dict(key="N225", name="日經225", group="A", kind="index", dp=0,
         chain=[("yahoo", "^N225")], monthly=True),
    # ---- B -----------------------------------------------------------------
    dict(key="SHCOMP", name="上證綜合", group="B", kind="index", dp=0,
         chain=[("sina", "sh000001"), ("yahoo", "000001.SS")], monthly=False),
    dict(key="SZCOMP", name="深圳成指", group="B", kind="index", dp=0,
         chain=[("sina", "sz399001"), ("yahoo", "399001.SZ")], monthly=False),
    dict(key="HSI", name="恒生指數", group="B", kind="index", dp=0,
         chain=[("tencent", "hkHSI"), ("yahoo", "^HSI")], monthly=False),
    dict(key="HSTECH", name="恒生科技", group="B", kind="index", dp=0,
         chain=[("tencent", "hkHSTECH")], monthly=False),
    # ---- C -----------------------------------------------------------------
    dict(key="DJIA", name="Dow Jones", group="C", kind="index", dp=0,
         chain=[("yahoo", "^DJI")], monthly=True),
    dict(key="BRENT", name="Brent 期貨（近月）", group="C", kind="commodity", dp=2,
         chain=[("yahoo", "BZ=F")], monthly=False),
    dict(key="GOLD", name="國際黃金期貨（近月）", group="C", kind="commodity", dp=0,
         chain=[("yahoo", "GC=F")], monthly=False),
    dict(key="DXY", name="美元指數 DXY", group="C", kind="fx", dp=1,
         chain=[("yahoo", "DX-Y.NYB")], monthly=False),
    dict(key="USDJPY", name="美元／日圓", group="C", kind="fx", dp=1,
         chain=[("yahoo", "JPY=X")], monthly=False),
    dict(key="US2Y", name="美債2年殖利率", group="C", kind="yield", dp=0,
         chain=[("ust", "y2"), ("fred", "DGS2")], monthly=False),
    dict(key="US10Y", name="美債10年殖利率", group="C", kind="yield", dp=0,
         chain=[("ust", "y10"), ("fred", "DGS10")], monthly=False),
]

EXTRA = [
    dict(key="TSM", name="台積電 ADR", group="TW", kind="equity", dp=1,
         chain=[("yahoo", "TSM")], monthly=False),
    dict(key="VIX", name="VIX", group="MACRO", kind="index", dp=0,
         chain=[("cboe", None), ("yahoo", "^VIX")], monthly=False),
]

CORE_SIX = ["TAIEX", "DJIA", "IXIC", "SOX", "KOSPI", "N225"]

GROUP_TITLES = {
    "A": "A｜科技半導體連動組",
    "B": "B｜中國與香港市場組",
    "C": "C｜國際資金與宏觀組",
}

MONTHLY_SYMBOL = {  # yahoo symbol used for the long monthly series
    "TAIEX": "^TWII", "DJIA": "^DJI", "IXIC": "^IXIC",
    "SOX": "^SOX", "KOSPI": "^KS11", "N225": "^N225",
}
