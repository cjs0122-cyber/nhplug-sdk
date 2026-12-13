"""기간별 시세를 전략·백테스트용 OHLCV 로 정리한다.

세 API 의 캔들 필드명·타입이 모두 다르다(명세 261015):

  API                                   날짜/시간               시·고·저·종                         거래량 / 대금
  /krstock/quote/v1/period  Output_1    bsop_date/bsop_time    stck_oprc·hgpr·lwpr·prpr (문자열)   vol / tr_pbmn
  /gbstock/quote/v1/period  Output_1    trade_date/trade_time  open_prc·high·low·close_prc (숫자)  movolume / movalue
  /gbstock/.../symbolIndexFxPeriod O_1  bsop_date/bsop_time    ovrs_oprc·hgpr·lwpr·prpr (문자열)   vol / -
  /krstock/quote/v1/currentDaily O_0    bsop_date(YY/MM/DD?)   stck_oprc·hgpr·lwpr·clpr             acml_vol / acml_tr_pbmn

여기서는 모두 `Candle(date, time, open, high, low, close, volume, value)` 로 맞추고
**오래된 것 → 최신 순**으로 정렬하며 (date, time) 중복은 제거한다(연속조회 경계 중복 대비).

⚠️ 실호출 검증 전이다: 필드 대응은 명세 기준이며, 실제 응답의 날짜 서식(특히 currentDaily 의
   'YY/MM/DD' 표기)은 실호출로 확인해야 한다. 정리 못 한 값은 None 으로 남긴다(추측하지 않음).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

from . import gbstock, krstock
from ._core import Result, to_number


@dataclass(frozen=True)
class Candle:
    date: str            # YYYYMMDD
    time: str            # HHMMSS (일·주·월봉은 "" 일 수 있음)
    open: float | int | None
    high: float | int | None
    low: float | int | None
    close: float | int | None
    volume: float | int | None
    value: float | int | None = None   # 거래대금


#: 경로 → (블록, 날짜, 시간, 시, 고, 저, 종, 거래량, 대금)
FIELD_MAP = {
    "/krstock/quote/v1/period":
        ("Output_1", "bsop_date", "bsop_time", "stck_oprc", "stck_hgpr", "stck_lwpr", "stck_prpr", "vol", "tr_pbmn"),
    "/gbstock/quote/v1/period":
        ("Output_1", "trade_date", "trade_time", "open_prc", "high", "low", "close_prc", "movolume", "movalue"),
    "/gbstock/quote/v1/symbolIndexFxPeriod":
        ("Output_1", "bsop_date", "bsop_time", "ovrs_oprc", "ovrs_hgpr", "ovrs_lwpr", "ovrs_prpr", "vol", None),
    "/krstock/quote/v1/currentDaily":
        ("Output_0", "bsop_date", None, "stck_oprc", "stck_hgpr", "stck_lwpr", "stck_clpr", "acml_vol", "acml_tr_pbmn"),
}


def _date(v) -> str:
    """'20261211' · '2026/12/11' · '2026-12-11' → '20261211'. 'YY/MM/DD' → '20YYMMDD'. 그 외는 원문."""
    s = str(v or "").strip()
    digits = "".join(ch for ch in s if ch.isdigit())
    if len(digits) == 8:
        return digits
    if len(digits) == 6 and any(c in s for c in "/-."):
        return "20" + digits
    return s


def from_result(result: Result) -> list[Candle]:
    """기간별 시세 Result → Candle 리스트(오래된 → 최신)."""
    try:
        block, f_d, f_t, f_o, f_h, f_l, f_c, f_v, f_a = FIELD_MAP[result.path]
    except KeyError:
        raise ValueError(f"캔들로 정리할 수 없는 경로입니다: {result.path}") from None
    seen, out = set(), []
    for r in result.rows(block):
        d = _date(r.get(f_d))
        t = str(r.get(f_t) or "").strip() if f_t else ""
        if not d or (d, t) in seen:
            continue
        seen.add((d, t))
        out.append(Candle(
            date=d, time=t,
            open=to_number(r.get(f_o)), high=to_number(r.get(f_h)),
            low=to_number(r.get(f_l)), close=to_number(r.get(f_c)),
            volume=to_number(r.get(f_v)),
            value=to_number(r.get(f_a)) if f_a else None,
        ))
    out.sort(key=lambda c: (c.date, c.time))
    return out


def kr(iem_cd: str, *, gubun: str = krstock.DAY, count: int = 100, pages: int | None = 1,
       market_cd: str = "KRX", view_main_yn: str = "Y", edate=None, **kw) -> list[Candle]:
    """국내주식 일·주·월·년봉. 긴 기간은 pages 를 늘린다(한 페이지 = count 건)."""
    return from_result(krstock.period(iem_cd, gubun=gubun, array_cnt=count, market_cd=market_cd,
                                      view_main_yn=view_main_yn, edate=edate, pages=pages, **kw))


def gb(iem_cd: str, *, gubun: str = gbstock.DAY, count: int = 100, pages: int | None = 1,
       end_dt=None, market_cls: str = "1", **kw) -> list[Candle]:
    """해외주식 일·주·월봉(gubun 은 gbstock.DAY·WEEK·MONTH)."""
    return from_result(gbstock.period(iem_cd, gubun=gubun, count=count, end_dt=end_dt,
                                      market_cls=market_cls, pages=pages, **kw))


def index_fx(iem_cd: str, *, gubun: str = gbstock.IDX_DAY, count: int = 100, pages: int | None = 1,
             end_dt=None, **kw) -> list[Candle]:
    """해외 지수·환율 일·주·월봉(gubun 은 gbstock.IDX_DAY·IDX_WEEK·IDX_MONTH)."""
    return from_result(gbstock.index_fx_period(iem_cd, gubun=gubun, array_cnt=count, end_dt=end_dt,
                                               pages=pages, **kw))


def to_frame(candles: list[Candle]):
    """pandas DataFrame(인덱스=date) 으로. pandas 는 선택 의존성."""
    import pandas as pd
    df = pd.DataFrame([asdict(c) for c in candles])
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"], format="%Y%m%d", errors="coerce")
        df = df.set_index("date")
    return df
