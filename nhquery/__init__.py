"""nhquery — 나무증권(NH투자증권) Open API **조회 전용** 래퍼 (nhplug 위에 얹음).

명세(261015)의 조회·시세 API 38종 + 계좌 목록(/n2/acctinfo)을 이름 있는 함수로 감쌌다.
주문 API 는 넣지 않았고, `query()` 도 주문 경로를 호출 전에 거부한다.

    import nhquery as nq
    from nhquery import krstock, gbstock, candles

    nq.usable_accounts()                       # 현재 환경(모의/운영)에 맞는 계좌
    r = krstock.balance()                      # act_no 생략 → NHPLUG_DEFAULT_ACCOUNT
    print(r.rsp_msg)                           # 서버 메시지 그대로 — 성공 판단은 이 문장으로
    for row in r.rows("Output_1"):             # 보유 종목(명세 타입대로 int/float 정리됨)
        print(row["iem_nm"], row["itg_bnc_qty"])

    bars = candles.kr("005930", count=200)     # OHLCV, 오래된 → 최신

🔴 nhplug 와 같은 원칙: `rsp_cd` 로 성공/실패를 판정하지 않는다. HTTP 오류만 NhplugError 로 올라오고,
   HTTP 200 은 Result 로 온다. 기대한 블록이 있는지는 `Result.require()` 로, 의미는 `rsp_msg` 로 확인한다.
"""
from nhplug import NhplugError

from . import candles, gbstock, krstock
from ._core import (EnvUnavailable, InputError, NhqueryError, ReadOnlyViolation, Result,
                    UnexpectedResponse, current_env, query)
from .common import account_list, accounts, usable_accounts

__all__ = [
    "krstock", "gbstock", "candles",
    "query", "Result", "current_env",
    "account_list", "accounts", "usable_accounts",
    "NhqueryError", "InputError", "EnvUnavailable", "ReadOnlyViolation", "UnexpectedResponse",
    "NhplugError",
]
