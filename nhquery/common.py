"""공통: 계좌 목록(/n2/acctinfo)과 계좌·날짜 기본값 처리."""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

from . import _core, _spec
from ._core import InputError, Result

#: acct_type → (환경, 설명)   — snippets/common/list_accounts 와 같은 표
ACCT_TYPES = {
    "01": ("live", "운영 (일반)"),
    "02": ("live", "운영 (주문대리인)"),
    "03": ("mock", "모의투자"),
}

DEFAULT_ACCOUNT_VAR = "NHPLUG_DEFAULT_ACCOUNT"   # nhplug-mcp 와 같은 변수명

KST = timezone(timedelta(hours=9))


def today() -> str:
    """한국 시간 기준 오늘 YYYYMMDD."""
    return datetime.now(KST).strftime("%Y%m%d")


def ymd(value) -> str | None:
    """date/datetime/'YYYY-MM-DD'/'YYYYMMDD' → 'YYYYMMDD'. None 은 None."""
    if value is None:
        return None
    if hasattr(value, "strftime"):
        return value.strftime("%Y%m%d")
    s = str(value).strip().replace("-", "").replace("/", "").replace(".", "")
    if len(s) != 8 or not s.isdigit():
        raise InputError(f"날짜 형식은 YYYYMMDD 입니다: {value!r}")
    return s


def acct(act_no: str | None) -> str:
    """계좌번호. 생략하면 NHPLUG_DEFAULT_ACCOUNT. 둘 다 없으면 InputError."""
    v = (act_no or os.environ.get(DEFAULT_ACCOUNT_VAR) or "").strip()
    if not v:
        raise InputError(
            "계좌번호(act_no)가 필요합니다. 인자로 넘기거나 .env 에 "
            f"{DEFAULT_ACCOUNT_VAR} 를 설정하세요. 목록은 nhquery.accounts() 로 확인합니다."
        )
    return v


def account_list(*, timeout: int = 10) -> Result:
    """계좌 목록 원본(POST /n2/acctinfo). Output_0[].acct_no · acct_type."""
    return _core.query(_spec.ACCTINFO.path, {}, op=_spec.ACCTINFO, timeout=timeout)


def accounts(result: Result | None = None) -> list[dict]:
    """계좌 목록 + 환경 정보. usable=True 면 현재 NHPLUG_BASE_URL 환경에서 쓸 수 있는 계좌.

    🔴 acct_type 03 은 모의투자(moapi), 01·02 는 운영(api) 전용이다. 첫 계좌를 무조건 쓰지 말 것.
    """
    result = result or account_list()
    env = _core.current_env()
    out = []
    for a in result.rows("Output_0"):
        code = str(a.get("acct_type") or "").strip()
        acct_env, desc = ACCT_TYPES.get(code, ("unknown", f"미정의 코드({code or '없음'})"))
        out.append({
            "acct_no": a.get("acct_no"),
            "acct_type": code,
            "env": acct_env,
            "desc": desc,
            "usable": env == "unknown" or acct_env == "unknown" or acct_env == env,
        })
    return out


def usable_accounts(result: Result | None = None) -> list[dict]:
    """현재 환경에서 쓸 수 있는 계좌만."""
    return [a for a in accounts(result) if a["usable"]]
