"""국내주식 조회·시세 — 명세(261015)의 조회 API 25종 전부. 주문 API 는 없다.

공통 규칙
  - 모든 함수는 `Result` 를 돌려준다. `.rows()`·`.record()` 로 블록을 꺼내고, `.rsp_msg` 를 읽는다.
  - `act_no` 를 생략하면 `.env` 의 NHPLUG_DEFAULT_ACCOUNT 를 쓴다.
  - 날짜는 'YYYYMMDD'·'YYYY-MM-DD'·date 모두 받는다. 생략 가능한 날짜는 한국시간 오늘.
  - `pages`: 연속조회 페이지 수. 1=첫 페이지, None=끝까지. 계좌 조회는 기본 None(합계가
    마지막 페이지에 오는 API 가 있어서), 시세는 기본 1.
  - `extra`: 명세에 있는 나머지 선택 입력을 dict 로 그대로 넘긴다(명세에 없는 키는 InputError).
  - 시세 API 는 명세상 **운영(live) 전용**이다. 모의투자 서버로 설정돼 있으면 시세만 운영 서버로
    보낸다(읽기 전용·계좌 불필요). 끄려면 NHQUERY_QUOTE_ROUTE=off.

🔴 기본값 메모(AGENTS.md 근거)
  - 시세 market_cd 기본 KRX: UNT + 정규장은 2026-09-14 이후 데이터만 온다(실측 2026-11-10).
  - view_main_yn="Y"(정규장)·aly_qut_cd="1"(정규장) — 필수이며 빠뜨리면 실패한다.
  - 기간별 gubun 은 국내 1.일 2.주 3.월 4.년 — **해외와 다르다.** 상수 DAY·WEEK·MONTH·YEAR 를 쓴다.
"""
from __future__ import annotations

from ._core import Result, call_op
from .common import acct, today, ymd

# 국내 기간별 주기(gubun) — 해외(gbstock.DAY="3")와 다르다
DAY, WEEK, MONTH, YEAR, MINUTE, SECOND, TICK = "1", "2", "3", "4", "5", "6", "7"

_P = "/krstock"


# ================================================================ 조회 (Inquiry)
def daily_order_execution(act_no: str | None = None, orr_dt=None, *, orr_mkt_cd: str = "00",
                          ost_cns_dit: str = "0", itg_orr_no: int | None = None,
                          pages: int | None = None, timeout: int = 10, extra: dict | None = None) -> Result:
    """주식일별주문체결조회. Output_0[] = 주문·체결 내역.

    orr_mkt_cd: 00.전체 01.거래소 02.코스닥 03.K-OTC 06.코넥스 / ost_cns_dit: 0.전체 1.체결 2.미체결
    """
    return call_op(f"{_P}/inquiry/v1/dailyOrderExecution", pages, timeout, extra,
                   act_no=acct(act_no), orr_dt=ymd(orr_dt) or today(), orr_mkt_cd=orr_mkt_cd,
                   ost_cns_dit=ost_cns_dit, itg_orr_no=itg_orr_no)


def balance(act_no: str | None = None, *, qut_dit_cd: str = "UNT", aly_qut_cd: str = "1",
            bnc_bse_cd: str = "5", ltg_aot_dit_cd: str = "9", aet_bse: str = "2",
            pages: int | None = None, timeout: int = 10, extra: dict | None = None) -> Result:
    """주식잔고조회. Output_0 = 계좌 합계(예수금·총평가 등), Output_1[] = 보유 종목.

    합계(총평가금액 등)는 **잔고를 모두 조회한 뒤에** 오므로 기본 pages=None(끝까지).
    bnc_bse_cd: 1.체결기준 5.현재가기준 / ltg_aot_dit_cd: 1.상장 9.전체 / aet_bse: 1.순자산 2.총자산
    qut_dit_cd: UNT·KRX·NXT(시장) / aly_qut_cd: 1.정규장 2.전체장(시간대) — 둘 다 필수
    """
    return call_op(f"{_P}/inquiry/v1/balance", pages, timeout, extra,
                   act_no=acct(act_no), bnc_bse_cd=bnc_bse_cd, ltg_aot_dit_cd=ltg_aot_dit_cd,
                   aet_bse=aet_bse, qut_dit_cd=qut_dit_cd, aly_qut_cd=aly_qut_cd)


def buyable_quantity(iem_cd: str, act_no: str | None = None, *, orr_pr: int | None = None,
                     nmn_pr_tp_cd: str | None = None, ost_dit_cd: str = "1",
                     cfd_lon_cd: str | None = None, lon_dt=None,
                     timeout: int = 10, extra: dict | None = None) -> Result:
    """매수가능수량조회. Output_0 = 가능 수량·금액.

    orr_pr 를 주면 01.보통가(지정가), 생략하면 05.시장가 기준. ost_dit_cd: 1.현금 2.신용 3.매입자금대출
    """
    tp = nmn_pr_tp_cd or ("01" if orr_pr is not None else "05")
    return call_op(f"{_P}/inquiry/v1/buyableQuantity", 1, timeout, extra,
                   ost_dit_cd=ost_dit_cd, act_no=acct(act_no), iem_cd=iem_cd, nmn_pr_tp_cd=tp,
                   orr_pr=orr_pr, cfd_lon_cd=cfd_lon_cd, lon_dt=ymd(lon_dt))


def sellable_quantity(iem_cd: str, act_no: str | None = None, *, cfd_lon_cd: str = "00",
                      lon_dt=None, timeout: int = 10, extra: dict | None = None) -> Result:
    """매도가능수량조회. Output_0.sll_pbl_qty. iem_cd 는 실제로 필수(AGENTS.md)."""
    return call_op(f"{_P}/inquiry/v1/sellableQuantity", 1, timeout, extra,
                   act_no=acct(act_no), iem_cd=iem_cd, cfd_lon_cd=cfd_lon_cd, lon_dt=ymd(lon_dt))


def short_sellable_quantity(iem_cd: str | None = None, *, pages: int | None = None,
                            timeout: int = 10, extra: dict | None = None) -> Result:
    """대주가능종목수량조회. Output_0[]. iem_cd 생략 시 전체 종목."""
    return call_op(f"{_P}/inquiry/v1/shortSellableQuantity", pages, timeout, extra, iem_cd=iem_cd)


def reserved_orders(act_no: str | None = None, *, sby_dit_cd: str = "0", bkg_orr_tp_cd: str = "0",
                    bkg_orr_rtn_dt=None, iem_cd: str | None = None, cfd_lon_cd: str | None = None,
                    bkg_orr_can_dit_cd: str | None = None,
                    pages: int | None = None, timeout: int = 10, extra: dict | None = None) -> Result:
    """주식예약주문조회 (명세상 운영 전용). Output_0 요약, Output_1[] 예약주문.

    sby_dit_cd: 0.전체 1.매도 2.매수 / bkg_orr_tp_cd: 0.전체 1.일반 2.기간(잔량) 3.기간(수량)
    """
    return call_op(f"{_P}/inquiry/v1/reservedInquiry", pages, timeout, extra,
                   act_no=acct(act_no), sby_dit_cd=sby_dit_cd, bkg_orr_tp_cd=bkg_orr_tp_cd,
                   bkg_orr_rtn_dt=ymd(bkg_orr_rtn_dt), iem_cd=iem_cd, cfd_lon_cd=cfd_lon_cd,
                   bkg_orr_can_dit_cd=bkg_orr_can_dit_cd)


def realized_pnl(act_no: str | None = None, *, iqr_dit_cd1: str = "0", fee_dit_cd: str = "1",
                 qut_dit_cd: str = "UNT", aly_qut_cd: str = "1",
                 pages: int | None = None, timeout: int = 10, extra: dict | None = None) -> Result:
    """주식잔고조회_실현손익. Output_0 합계, Output_1[] 종목별.

    iqr_dit_cd1: 0.전체 1.잔고종목 2.당일매매 / fee_dit_cd: 1.온라인 2.영업점
    """
    return call_op(f"{_P}/inquiry/v1/realizedPnl", pages, timeout, extra,
                   act_no=acct(act_no), iqr_dit_cd1=iqr_dit_cd1, fee_dit_cd=fee_dit_cd,
                   qut_dit_cd=qut_dit_cd, aly_qut_cd=aly_qut_cd)


def asset_status(act_no: str | None = None, *, eal_aly_cd: str = "2", aet_bse: str = "2",
                 qut_dit_cd: str = "UNT", aly_qut_cd: str = "1",
                 pages: int | None = None, timeout: int = 10, extra: dict | None = None) -> Result:
    """투자계좌자산현황조회. Output_0 합계, Output_1[] 자산별.

    eal_aly_cd: 1.장부가 2.시가평가 / aet_bse: 1.순자산 2.총자산
    """
    return call_op(f"{_P}/inquiry/v1/assetStatus", pages, timeout, extra,
                   act_no=acct(act_no), eal_aly_cd=eal_aly_cd, aet_bse=aet_bse,
                   qut_dit_cd=qut_dit_cd, aly_qut_cd=aly_qut_cd)


def daily_pnl(start, end=None, act_no: str | None = None, *, iem_cd: str | None = None,
              pages: int | None = None, timeout: int = 10, extra: dict | None = None) -> Result:
    """실현손익일별합산조회. Output_0 합계, Output_1[] 일별. end 생략 시 오늘."""
    return call_op(f"{_P}/inquiry/v1/dailyPnl", pages, timeout, extra,
                   act_no=acct(act_no), iem_cd=iem_cd, iqr_sta_dt=ymd(start), iqr_end_dt=ymd(end) or today())


def trading_pnl(start, end=None, act_no: str | None = None, *,
                pages: int | None = None, timeout: int = 10, extra: dict | None = None) -> Result:
    """종목별실현손익현황조회. Output_0 합계, Output_1[] 종목별."""
    return call_op(f"{_P}/inquiry/v1/tradingPnl", pages, timeout, extra,
                   act_no=acct(act_no), iqr_sta_dt=ymd(start), iqr_end_dt=ymd(end) or today())


def daily_trading_pnl(iem_cd: str, start, end=None, act_no: str | None = None, *,
                      pages: int | None = None, timeout: int = 10, extra: dict | None = None) -> Result:
    """종목별실현손익일별매매내역조회. Output_0[] 일별 매매."""
    return call_op(f"{_P}/inquiry/v1/dailyTradingPnl", pages, timeout, extra,
                   act_no=acct(act_no), iqr_sta_dt=ymd(start), iqr_end_dt=ymd(end) or today(), iem_cd=iem_cd)


def integrated_margin(act_no: str | None = None, *, pages: int | None = None,
                      timeout: int = 10, extra: dict | None = None) -> Result:
    """주식통합증거금 현황 (명세상 운영 전용). Output_0, Output_1[]."""
    return call_op(f"{_P}/inquiry/v1/integratedMargin", pages, timeout, extra, act_no=acct(act_no))


def rights_held(act_no: str | None = None, *, sta_dt=None, rit_tp_cd: str | None = None,
                pages: int | None = None, timeout: int = 10, extra: dict | None = None) -> Result:
    """기간별계좌권리현황조회(보유) (명세상 운영 전용). rit_tp_cd 01.배당 02.유상 03.무상 …"""
    return call_op(f"{_P}/inquiry/v1/rightsHeld", pages, timeout, extra,
                   act_no=acct(act_no), sta_dt=ymd(sta_dt), rit_tp_cd=rit_tp_cd)


def rights_scheduled(act_no: str | None = None, *, pages: int | None = None,
                     timeout: int = 10, extra: dict | None = None) -> Result:
    """기간별계좌권리현황조회(예정) (명세상 운영 전용). Output_0[]."""
    return call_op(f"{_P}/inquiry/v1/rightsScheduled", pages, timeout, extra, act_no=acct(act_no))


# ================================================================ 시세 (Market Data) — 운영 전용
def current_price(iem_cd: str, *, market_cd: str = "KRX", timeout: int = 10,
                  extra: dict | None = None) -> Result:
    """주식현재가 시세. Output_0 = 현재가(stck_prpr)·정규장 기준값(main_cls_*) 등, Output_1[] 호가, Output_2."""
    return call_op(f"{_P}/quote/v1/currentPrice", 1, timeout, extra, market_cd=market_cd, iem_cd=iem_cd)


def current_execution(iem_cd: str, *, market_cd: str = "KRX", view_main_yn: str = "Y",
                      array_cnt: int | None = None, pages: int | None = 1,
                      timeout: int = 10, extra: dict | None = None) -> Result:
    """주식현재가 당일시간대별체결. Output_0[] 체결, Output_1 요약."""
    return call_op(f"{_P}/quote/v1/currentExecution", pages, timeout, extra,
                   market_cd=market_cd, iem_cd=iem_cd, array_cnt=array_cnt, view_main_yn=view_main_yn)


def current_daily(iem_cd: str, *, market_cd: str = "KRX", view_main_yn: str = "Y",
                  array_cnt: int | None = 30, pages: int | None = 1,
                  timeout: int = 10, extra: dict | None = None) -> Result:
    """주식현재가 일자별. Output_0[] = 일자·시고저종·거래량(최신이 앞)."""
    return call_op(f"{_P}/quote/v1/currentDaily", pages, timeout, extra,
                   market_cd=market_cd, iem_cd=iem_cd, array_cnt=array_cnt, view_main_yn=view_main_yn)


def current_investor(iem_cd: str, *, market_cd: str = "KRX", array_cnt: int = 10,
                     pages: int | None = 1, timeout: int = 10, extra: dict | None = None) -> Result:
    """주식현재가 투자자(일자별 투자자 매매). Output_0[]."""
    return call_op(f"{_P}/quote/v1/currentInvestor", pages, timeout, extra,
                   market_cd=market_cd, iem_cd=iem_cd, array_cnt=array_cnt)


def period(iem_cd: str, *, gubun: str = DAY, array_cnt: int = 100, market_cd: str = "KRX",
           view_main_yn: str = "Y", edate=None, maxavg: str | None = None,
           xtick: str | None = None, today_cls_code: str | None = None,
           pages: int | None = 1, timeout: int = 10, extra: dict | None = None) -> Result:
    """국내주식 기간별 시세. Output_0 종목 요약, Output_1[] 캔들(최신이 앞, 값은 문자열).

    gubun: DAY·WEEK·MONTH·YEAR (분·초·틱은 xtick·today_cls_code 추가). 캔들 정리는 nhquery.candles.
    edate: 종료일(생략 시 서버 기본=최근). 더 과거가 필요하면 pages 를 늘린다(연속조회).
    """
    return call_op(f"{_P}/quote/v1/period", pages, timeout, extra,
                   market_cd=market_cd, iem_cd=iem_cd, gubun=gubun, array_cnt=array_cnt,
                   view_main_yn=view_main_yn, edate=ymd(edate), maxavg=maxavg, xtick=xtick,
                   today_cls_code=today_cls_code)


def after_hours_current(iem_cd: str, *, timeout: int = 10, extra: dict | None = None) -> Result:
    """국내주식 시간외현재가. Output_0, Output_1."""
    return call_op(f"{_P}/quote/v1/afterHoursCurrent", 1, timeout, extra, iem_cd=iem_cd)


def after_hours_daily(iem_cd: str, *, date=None, array_cnt: int = 30, maxavg: str = "0",
                      gubun: str = "1", pages: int | None = 1, timeout: int = 10,
                      extra: dict | None = None) -> Result:
    """주식현재가 시간외일자별주가. Output_0[], Output_1[].

    gubun: 1.정규장 2.정규장+시간외단일가 그외.정규장+당일시간외단일가. date 생략 시 오늘.
    """
    return call_op(f"{_P}/quote/v1/currentAfterHoursDaily", pages, timeout, extra,
                   iem_cd=iem_cd, date=ymd(date) or today(), array_cnt=array_cnt, maxavg=maxavg, gubun=gubun)


def after_hours_execution(iem_cd: str, *, pages: int | None = 1, timeout: int = 10,
                          extra: dict | None = None) -> Result:
    """주식현재가 시간외시간별체결. Output_0[]."""
    return call_op(f"{_P}/quote/v1/currentAfterHoursExecution", pages, timeout, extra, iem_cd=iem_cd)


def after_hours_expected(iem_cd: str, *, pages: int | None = 1, timeout: int = 10,
                         extra: dict | None = None) -> Result:
    """주식현재가 시간외시간별예상. Output_0[]."""
    return call_op(f"{_P}/quote/v1/afterHoursExpected", pages, timeout, extra, iem_cd=iem_cd)


def etf_current(iem_cd: str, *, timeout: int = 10, extra: dict | None = None) -> Result:
    """ETF/ETN 현재가. Output_0~Output_4 (현재가·호가·NAV 등)."""
    return call_op(f"{_P}/quote/v1/etfCurrent", 1, timeout, extra, iem_cd=iem_cd)


def etf_components(iem_cd: str, *, pages: int | None = 1, timeout: int = 10,
                   extra: dict | None = None) -> Result:
    """ETF 구성종목시세. Output_0[]."""
    return call_op(f"{_P}/quote/v1/etfComponents", pages, timeout, extra, iem_cd=iem_cd)


#: 경로 → 함수. 명세의 국내 조회 API 가 빠짐없이 감싸졌는지 테스트가 이 표로 확인한다.
FUNCTIONS = {
    f"{_P}/inquiry/v1/dailyOrderExecution": daily_order_execution,
    f"{_P}/inquiry/v1/balance": balance,
    f"{_P}/inquiry/v1/buyableQuantity": buyable_quantity,
    f"{_P}/inquiry/v1/sellableQuantity": sellable_quantity,
    f"{_P}/inquiry/v1/shortSellableQuantity": short_sellable_quantity,
    f"{_P}/inquiry/v1/reservedInquiry": reserved_orders,
    f"{_P}/inquiry/v1/realizedPnl": realized_pnl,
    f"{_P}/inquiry/v1/assetStatus": asset_status,
    f"{_P}/inquiry/v1/dailyPnl": daily_pnl,
    f"{_P}/inquiry/v1/tradingPnl": trading_pnl,
    f"{_P}/inquiry/v1/dailyTradingPnl": daily_trading_pnl,
    f"{_P}/inquiry/v1/integratedMargin": integrated_margin,
    f"{_P}/inquiry/v1/rightsHeld": rights_held,
    f"{_P}/inquiry/v1/rightsScheduled": rights_scheduled,
    f"{_P}/quote/v1/currentPrice": current_price,
    f"{_P}/quote/v1/currentExecution": current_execution,
    f"{_P}/quote/v1/currentDaily": current_daily,
    f"{_P}/quote/v1/currentInvestor": current_investor,
    f"{_P}/quote/v1/period": period,
    f"{_P}/quote/v1/afterHoursCurrent": after_hours_current,
    f"{_P}/quote/v1/currentAfterHoursDaily": after_hours_daily,
    f"{_P}/quote/v1/currentAfterHoursExecution": after_hours_execution,
    f"{_P}/quote/v1/afterHoursExpected": after_hours_expected,
    f"{_P}/quote/v1/etfCurrent": etf_current,
    f"{_P}/quote/v1/etfComponents": etf_components,
}
