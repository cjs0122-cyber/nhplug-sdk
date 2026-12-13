"""해외주식 조회·시세 — 명세(261015)의 조회 API 13종 전부. 주문 API 는 없다.

공통 규칙은 nhquery.krstock 머리말과 같다(Result 반환, act_no 기본값, 날짜 형식, pages, extra).

🔴 주기 코드(gubun)가 API 마다 다르다 — 그대로 옮기면 **오류 없이 다른 봉**이 온다.
   해외 개별종목 period          1.틱 2.분 3.일 4.주 5.월   → DAY="3" WEEK="4" MONTH="5"
   해외 지수·환율 symbolIndexFxPeriod  1.일 2.주 3.월        → IDX_DAY="1" IDX_WEEK="2" IDX_MONTH="3"
   국내 period                    1.일 2.주 3.월 4.년 …
🔴 매도가능수량은 별도 API 가 없고 buyable_amount(pcs_dit="3") 이다 → sellable_quantity() 로 감쌌다.

국가코드 fc_sec_trd_nat_cd: 200.미국 070.일본 120.홍콩 160.상해 170.심천
"""
from __future__ import annotations

from ._core import Result, call_op
from .common import acct, today, ymd

# 개별종목 기간별(period) 주기 — 국내와 다르다
TICK, MINUTE, DAY, WEEK, MONTH = "1", "2", "3", "4", "5"
# 지수·환율 기간별(symbolIndexFxPeriod) 주기 — 개별종목과도 다르다
IDX_DAY, IDX_WEEK, IDX_MONTH = "1", "2", "3"

US, JP, HK, SH, SZ = "200", "070", "120", "160", "170"

_P = "/gbstock"


# ================================================================ 조회 (Inquiry)
def buyable_amount(iem_cd: str, act_no: str | None = None, *, pcs_dit: str = "2",
                   nat_cd: str = US, price: float | None = None, wtm_cur_knd_cd: str = "2",
                   oss_orr_knd_cd: str = "1", ahi_nmn_pr_tp_cd: str | None = None,
                   cfd_lon_cd: str | None = None, lon_dt=None,
                   timeout: int = 10, extra: dict | None = None) -> Result:
    """해외주식 매수가능금액·수량 / 매도가능수량. Output_0.

    pcs_dit: 1.매수가능금액 2.매수가능수량 3.매도가능수량 4.예약매수 5.예약매도
    price 를 주면 00.지정가, 생략하면 03.시장가. wtm_cur_knd_cd: 1.거래국통화 2.원화
    """
    tp = ahi_nmn_pr_tp_cd or ("00" if price is not None else "03")
    return call_op(f"{_P}/inquiry/v1/buyableAmount", 1, timeout, extra,
                   act_no=acct(act_no), pcs_dit=pcs_dit, fc_sec_trd_nat_cd=nat_cd, iem_cd=iem_cd,
                   fc_orr_uit_pr=price, wtm_cur_knd_cd=wtm_cur_knd_cd, oss_orr_knd_cd=oss_orr_knd_cd,
                   ahi_nmn_pr_tp_cd=tp, cfd_lon_cd=cfd_lon_cd, lon_dt=ymd(lon_dt))


def sellable_quantity(iem_cd: str, act_no: str | None = None, *, nat_cd: str = US,
                      timeout: int = 10, extra: dict | None = None) -> Result:
    """해외주식 매도가능수량 = buyable_amount(pcs_dit="3"). Output_0.sll_pbl_qty."""
    return buyable_amount(iem_cd, act_no, pcs_dit="3", nat_cd=nat_cd, timeout=timeout, extra=extra)


def order_executions(act_no: str | None = None, orr_dt=None, *, oss_sby_dit_cd: str = "0",
                     sot_dit: str = "0", ost_cns_dit: str = "0", iem_cd: str | None = None,
                     orr_no: int | None = None, pages: int | None = None,
                     timeout: int = 10, extra: dict | None = None) -> Result:
    """해외주식 주문체결내역(/unexecuted). Output_0[].

    oss_sby_dit_cd: 0.전체 1.매도 2.매수 / sot_dit: 0.주문번호순 1.역순 / ost_cns_dit: 0.전체 1.체결 2.미체결
    """
    return call_op(f"{_P}/inquiry/v1/unexecuted", pages, timeout, extra,
                   orr_dt=ymd(orr_dt) or today(), act_no=acct(act_no), iem_cd=iem_cd,
                   oss_sby_dit_cd=oss_sby_dit_cd, sot_dit=sot_dit, orr_no=orr_no, ost_cns_dit=ost_cns_dit)


def balance(act_no: str | None = None, *, nat_cd: str = US, cur_cd: str = "USD",
            qut_iqr_dit_cd: str = "9", xns_dit_cd: str | None = "1",
            pages: int | None = None, timeout: int = 10, extra: dict | None = None) -> Result:
    """해외주식 잔고. Output_0 합계, Output_1[] 보유 종목.

    qut_iqr_dit_cd: 1.정규장 9.전체 / cur_cd: KRW(전체)·USD·CNY·HKD·JPY / xns_dit_cd: 0.비용미포함 1.포함
    """
    return call_op(f"{_P}/inquiry/v1/balance", pages, timeout, extra,
                   act_no=acct(act_no), qut_iqr_dit_cd=qut_iqr_dit_cd, fc_sec_trd_nat_cd=nat_cd,
                   cur_cd=cur_cd, xns_dit_cd=xns_dit_cd)


def reserved_orders(act_no: str | None = None, bkg_orr_dt=None, *, fc_mkt_dit_cd: str = "000",
                    sby_dit_cd: str = "0", bkg_orr_can_yn: str = "0", oss_orr_knd_cd: str = "0",
                    bkg_orr_tp_cd: str = "0", wtm_cur_knd_cd: str = "0", iem_cd: str | None = None,
                    pages: int | None = None, timeout: int = 10, extra: dict | None = None) -> Result:
    """해외주식 예약주문조회. Output_0[]. 코드 0/000 = 전체."""
    return call_op(f"{_P}/inquiry/v1/reservedInquiry", pages, timeout, extra,
                   fc_mkt_dit_cd=fc_mkt_dit_cd, bkg_orr_dt=ymd(bkg_orr_dt) or today(), act_no=acct(act_no),
                   iem_cd=iem_cd, sby_dit_cd=sby_dit_cd, bkg_orr_can_yn=bkg_orr_can_yn,
                   oss_orr_knd_cd=oss_orr_knd_cd, bkg_orr_tp_cd=bkg_orr_tp_cd, wtm_cur_knd_cd=wtm_cur_knd_cd)


def stop_reserved_orders(act_no: str | None = None, bkg_orr_dt=None, *, cns_dit_cd: str = "0",
                         bkg_orr_can_yn: str = "0", nmn_pr_tp_cd: str = "0",
                         pages: int | None = None, timeout: int = 10, extra: dict | None = None) -> Result:
    """해외주식 STOP 예약주문조회. Output_0[]. nmn_pr_tp_cd: 0.전체 1.STOP 2.STOP LIMIT 3.지정가"""
    return call_op(f"{_P}/inquiry/v1/stopReservedInquiry", pages, timeout, extra,
                   bkg_orr_dt=ymd(bkg_orr_dt) or today(), act_no=acct(act_no), cns_dit_cd=cns_dit_cd,
                   bkg_orr_can_yn=bkg_orr_can_yn, nmn_pr_tp_cd=nmn_pr_tp_cd)


def daily_transactions(start, end=None, act_no: str | None = None, *, act_trd_cfc_cd: str = "00",
                       iem_mlf_cd: str = "00001", iem_cd: str | None = None,
                       pages: int | None = None, timeout: int = 10, extra: dict | None = None) -> Result:
    """해외주식 일별거래내역. Output_0[] 거래, Output_1 합계.

    act_trd_cfc_cd: 00.전체 01.입금 02.출금 03.입고 04.출고 05.매수 06.매도 / iem_mlf_cd 00001.외화주식
    """
    return call_op(f"{_P}/inquiry/v1/dailyTransaction", pages, timeout, extra,
                   act_no=acct(act_no), iqr_sta_dt=ymd(start), iqr_end_dt=ymd(end) or today(),
                   act_trd_cfc_cd=act_trd_cfc_cd, iem_mlf_cd=iem_mlf_cd, iem_cd=iem_cd)


def period_pnl(start, end=None, act_no: str | None = None, *, iqr_dit: str = "2",
               iem_cd: str | None = None, trd_cur_cd: str | None = None, nat_cd: str | None = None,
               pages: int | None = None, timeout: int = 10, extra: dict | None = None) -> Result:
    """해외주식 기간손익. Output_0 합계, Output_1[] 일자·종목별. iqr_dit: 1.거래통화 2.원화 기준"""
    return call_op(f"{_P}/inquiry/v1/periodPnl", pages, timeout, extra,
                   act_no=acct(act_no), iqr_dit=iqr_dit, sta_orr_dt=ymd(start), end_orr_dt=ymd(end) or today(),
                   iem_cd=iem_cd, trd_cur_cd=trd_cur_cd, fc_sec_trd_nat_cd=nat_cd)


def period_pnl_detail(orr_dt, act_no: str | None = None, *, iqr_dit: str = "2", nat_cd: str = US,
                      trd_cur_cd: str = "USD", iem_cd: str | None = None,
                      pages: int | None = None, timeout: int = 10, extra: dict | None = None) -> Result:
    """해외주식 기간손익 상세(특정 주문일). Output_0[]."""
    return call_op(f"{_P}/inquiry/v1/periodPnlDetail", pages, timeout, extra,
                   act_no=acct(act_no), iqr_dit=iqr_dit, iem_cd=iem_cd, orr_dt=ymd(orr_dt),
                   fc_sec_trd_nat_cd=nat_cd, trd_cur_cd=trd_cur_cd)


def margin(act_no: str | None = None, *, pages: int | None = None, timeout: int = 10,
           extra: dict | None = None) -> Result:
    """해외증거금 통화별조회. Output_0[] 통화별."""
    return call_op(f"{_P}/inquiry/v1/margin", pages, timeout, extra, act_no=acct(act_no))


# ================================================================ 시세 (Market Data) — 운영 전용
def current_price(iem_cd: str, *, timeout: int = 10, extra: dict | None = None) -> Result:
    """해외주식 현재가상세. Output_0. iem_cd 는 티커(AAPL)."""
    return call_op(f"{_P}/quote/v1/current", 1, timeout, extra, iem_cd=iem_cd)


def execution_trend(iem_cd: str, *, period_type: str = "2", req_cnt: int = 30,
                    pages: int | None = 1, timeout: int = 10, extra: dict | None = None) -> Result:
    """해외주식 체결추이. Output_0[]. period_type: 1.시간별 2.일별"""
    return call_op(f"{_P}/quote/v1/executionTrend", pages, timeout, extra,
                   period_type=period_type, req_cnt=req_cnt, iem_cd=iem_cd)


def period(iem_cd: str, *, gubun: str = DAY, count: int = 100, end_dt=None, market_cls: str = "1",
           xtick: str = "0001", today_cls: str = "0", maxavg: str = "0",
           pages: int | None = 1, timeout: int = 10, extra: dict | None = None) -> Result:
    """해외주식 기간별 시세(개별종목). Output_0[] 요약, Output_1[] 캔들(최신이 앞, 숫자).

    gubun: DAY="3"·WEEK="4"·MONTH="5" (국내와 다름). market_cls: 0.전체 1.정규장. end_dt 생략 시 오늘.
    """
    return call_op(f"{_P}/quote/v1/period", pages, timeout, extra,
                   iem_cd=iem_cd, end_dt=ymd(end_dt) or today(), count=count, maxavg=maxavg,
                   gubun=gubun, xtick=xtick, today_cls=today_cls, market_cls=market_cls)


def index_fx_period(iem_cd: str, *, gubun: str = IDX_DAY, array_cnt: int = 100, end_dt=None,
                    today_cls: str = "0", maxavg: str = "0", xtick: str | None = None,
                    pages: int | None = 1, timeout: int = 10, extra: dict | None = None) -> Result:
    """해외 지수·환율 기간별 시세. Output_0 요약, Output_1[] 캔들(값은 문자열).

    gubun: IDX_DAY="1"·IDX_WEEK="2"·IDX_MONTH="3" (개별종목 period 와 다름). iem_cd 는 지수 SYMBOL.
    """
    return call_op(f"{_P}/quote/v1/symbolIndexFxPeriod", pages, timeout, extra,
                   iem_cd=iem_cd, end_dt=ymd(end_dt) or today(), array_cnt=array_cnt, maxavg=maxavg,
                   gubun=gubun, xtick=xtick, today_cls=today_cls)


FUNCTIONS = {
    f"{_P}/inquiry/v1/buyableAmount": buyable_amount,
    f"{_P}/inquiry/v1/unexecuted": order_executions,
    f"{_P}/inquiry/v1/balance": balance,
    f"{_P}/inquiry/v1/reservedInquiry": reserved_orders,
    f"{_P}/inquiry/v1/stopReservedInquiry": stop_reserved_orders,
    f"{_P}/inquiry/v1/dailyTransaction": daily_transactions,
    f"{_P}/inquiry/v1/periodPnl": period_pnl,
    f"{_P}/inquiry/v1/periodPnlDetail": period_pnl_detail,
    f"{_P}/inquiry/v1/margin": margin,
    f"{_P}/quote/v1/current": current_price,
    f"{_P}/quote/v1/executionTrend": execution_trend,
    f"{_P}/quote/v1/period": period,
    f"{_P}/quote/v1/symbolIndexFxPeriod": index_fx_period,
}
