"""KRX 코스피 업종지수의 긴 기록 → data/krx_sector.json  (company-log 시장 ▸ 퀀트 전략 「업종·테마별」 칸이 읽는다, 2026-12-24).

KRX 는 로그인해야 지수 기록을 주는데 그 계정이 이 저장소 Secrets(KRX_ID/KRX_PW)에만 있어서 여기서 받는다.
파일에는 업종마다 [날짜, 종가] 를 둔다 — 지난 해들은 월말 종가만, 올해는 하루 단위.
처음 한 번만 1997-12 부터 한 해씩 끊어 받고(KRX 조회 기간 제한), 그다음부터는 작년·올해만 다시 받는다.
"""
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pykrx import stock

OUT = Path(__file__).resolve().parent.parent / "data" / "krx_sector.json"
KST = timezone(timedelta(hours=9))
FIRST = 1997
CODES = range(1005, 1027)          # 코스피 업종지수(음식료~서비스). 1027 제조업은 묶음이라 뺀다
SLEEP = 1.0


def closes(code, frm, to):
    for i in range(3):
        try:
            df = stock.get_index_ohlcv(frm, to, code, name_display=False)
            if df is None or df.empty:
                return []
            return [[d.strftime("%Y%m%d"), round(float(c), 2)] for d, c in df["종가"].items() if float(c) > 0]
        except Exception as e:
            print(f"  {code} {frm}~{to} 실패({i + 1}/3): {type(e).__name__} {str(e)[:100]}")
            time.sleep(5)
    raise RuntimeError(f"{code} {frm}~{to} 못 받음")


def main():
    now = datetime.now(KST)
    cur, today = now.year, now.strftime("%Y%m%d")
    tickers = [t for t in stock.get_index_ticker_list(today, market="KOSPI")]
    names = {t: stock.get_index_ticker_name(t) for t in tickers}
    print("KOSPI 지수 목록:", ", ".join(f"{t}={n}" for t, n in names.items()))
    try:
        old = json.loads(OUT.read_text(encoding="utf-8"))["idx"]
    except Exception:
        old = {}
    idx = {}
    for t in tickers:
        if int(t) not in CODES:
            continue
        rows = {d: c for d, c in old.get(t, {}).get("rows", [])}
        have = max((int(d[:4]) for d in rows), default=0)
        y0 = FIRST if have < cur - 1 else cur - 1
        for y in range(y0, cur + 1):
            frm = f"{y}1201" if y == FIRST else f"{y}0101"
            for d, c in closes(t, frm, min(f"{y}1231", today)):
                rows[d] = c
            time.sleep(SLEEP)
        if now.strftime("%H%M") < "1600":
            rows.pop(today, None)
        ds = sorted(rows)
        if not ds:
            print(f"  {t} {names[t]}: 기록 없음 — 뺌")
            continue
        last = {}                                   # 지난 해는 월말만 남긴다
        for d in ds:
            last[d[:6]] = d
        keep = [d for d in ds if int(d[:4]) == cur or last[d[:6]] == d]
        idx[t] = {"name": names[t], "rows": [[d, rows[d]] for d in keep]}
        print(f"  {t} {names[t]}: {ds[0]}~{ds[-1]} · 남긴 줄 {len(keep)}")
    if len(idx) < 10:
        sys.exit(f"업종지수 {len(idx)}개뿐 — 파일을 안 바꿈")
    asof = max(v["rows"][-1][0] for v in idx.values())
    OUT.write_text(json.dumps({"asof": asof, "updated": now.strftime("%Y-%m-%d %H:%M"), "idx": idx},
                              ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"krx_sector | {asof} · 업종 {len(idx)}개")


if __name__ == "__main__":
    main()
