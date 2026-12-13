"""조회 공통 엔진: 입력 검사 → 환경 확인 → 호출(연속조회 포함) → 타입 정리 → Result.

🔴 nhplug 와 같은 원칙을 지킨다 — **업무 성공/실패를 `rsp_cd` 로 판정하지 않는다.**
   - HTTP 200 이 아니면 nhplug 가 `NhplugError` 를 올린다(그대로 통과시킨다).
   - HTTP 200 이면 `Result` 로 돌려준다. `rsp_cd`·`rsp_msg` 는 가공 없이 들어 있다.
   - "기대한 블록이 왔는가"는 `Result.require()` 로 호출자가 확인한다. 블록이 없으면
     `UnexpectedResponse` 에 서버의 `rsp_msg` 를 그대로 실어 올린다(판정이 아니라 **형태 확인**).
   명세 x-response-status: ① 기대 블록에 값이 있는지 → ② rsp_msg 문구 → ③ rsp_cd 는 로그용.

🔒 이 패키지는 **조회 전용**이다. 명세에서 주문으로 분류된 경로는 `query()` 가 호출 전에 거부한다.
"""
from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field
from typing import Any, Iterable

import nhplug
from nhplug import client as _client
from nhplug.auth import get_base_url

from . import _spec
from ._spec import Operation

#: 연속조회 안전 상한(무한 순회 방지). pages=None(끝까지)일 때 적용.
MAX_PAGES = 100

#: 모의투자 서버에서 제공하지 않는 **시세** API 를 운영 서버로 돌려 호출할지.
#:   "live" (기본) — 시세(/quote/)만 운영으로 보낸다. 계좌가 필요 없는 읽기 전용이라 안전하다.
#:   "off"         — 돌리지 않고 EnvUnavailable 을 올린다.
QUOTE_ROUTE_VAR = "NHQUERY_QUOTE_ROUTE"

_route_lock = threading.RLock()


class NhqueryError(Exception):
    """nhquery 자체 오류의 기반 클래스. (HTTP 오류는 nhplug.NhplugError 로 따로 올라온다)"""


class InputError(NhqueryError, ValueError):
    """호출 전에 막은 입력 오류 — 필수 입력 누락, 명세에 없는 필드."""


class EnvUnavailable(NhqueryError):
    """현재 환경(모의/운영)에서 명세상 제공되지 않는 API."""


class ReadOnlyViolation(NhqueryError):
    """조회 전용 패키지로 주문 경로를 호출하려 함."""


class UnexpectedResponse(NhqueryError):
    """HTTP 200 이지만 기대한 응답 블록이 없음. 서버의 rsp_cd·rsp_msg 를 그대로 싣는다."""

    def __init__(self, path: str, missing: list[str], rsp_cd, rsp_msg):
        self.path, self.missing, self.rsp_cd, self.rsp_msg = path, missing, rsp_cd, rsp_msg
        super().__init__(
            f"{path}: 기대한 블록 {', '.join(missing)} 이(가) 없습니다. "
            f"서버 메시지: {rsp_msg!r} (rsp_cd={rsp_cd})"
        )


# ---------------------------------------------------------------- 환경
def current_env(base_url: str | None = None) -> str:
    """'live' | 'mock' | 'unknown' — 호스트 접두어로 판별(브랜드 무관)."""
    host = (base_url or get_base_url()).split("//")[-1].split("/")[0].split(":")[0].lower()
    if host.startswith("moapi."):
        return "mock"
    if host.startswith("api."):
        return "live"
    return "unknown"


def _live_url_of(base_url: str) -> str:
    """같은 브랜드의 운영 주소. moapi.nhplug.com:8443 → api.nhplug.com:8443"""
    scheme, rest = base_url.split("://", 1)
    return f"{scheme}://{rest[2:]}" if rest.lower().startswith("moapi.") else base_url


# ---------------------------------------------------------------- 타입 정리
def _to_number(v: Any, kind: str):
    """명세 타입이 integer/number 인 값을 숫자로. 못 바꾸면 원래 값을 그대로 둔다."""
    if v is None or isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return int(v) if kind == "integer" and float(v).is_integer() else v
    if not isinstance(v, str):
        return v
    s = v.strip().replace(",", "")
    if s == "":
        return None
    if s.startswith("+"):
        s = s[1:]
    try:
        f = float(s)
    except ValueError:
        return v
    if kind == "integer" and f.is_integer():
        return int(f)
    return f


def coerce_row(row: dict, types: dict) -> dict:
    """한 레코드를 명세 타입대로 정리. 명세에 없는 필드는 손대지 않는다."""
    out = {}
    for k, v in row.items():
        t = types.get(k)
        if t in ("integer", "number"):
            out[k] = _to_number(v, t)
        elif t == "string" and isinstance(v, str):
            out[k] = v.strip()
        else:
            out[k] = v
    return out


def to_number(v: Any):
    """명세상 문자열이지만 실제로는 숫자인 값(국내 기간별 시세 등)을 숫자로. 정수면 int."""
    n = _to_number(v, "number")
    if isinstance(n, float) and n.is_integer():
        return int(n)
    return n


# ---------------------------------------------------------------- 결과
@dataclass
class Result:
    """조회 결과.

    Attributes:
        path:     호출 경로
        summary:  명세상 API 이름
        rsp_cd:   업무 코드(마지막 페이지) — 🔴 판정용으로 쓰지 말 것. 로그·문의용.
        rsp_msg:  업무 메시지(마지막 페이지) — 성공/실패는 이 문장을 읽고 판단한다.
        blocks:   "Output_N" → 타입 정리된 dict(객체 블록) 또는 list[dict](배열 블록)
        pages:    받은 페이지 수
        raw:      페이지별 원본 응답 본문(가공 없음)
        env:      실제 호출한 환경('live'|'mock'|'unknown')
    """
    path: str
    summary: str
    rsp_cd: str | None
    rsp_msg: str | None
    blocks: dict = field(default_factory=dict)
    pages: int = 0
    raw: list = field(default_factory=list)
    env: str = "unknown"

    def has(self, name: str = "Output_0") -> bool:
        """블록이 있고 비어 있지 않은가. (명세: 블록은 데이터가 있을 때만 내려온다)"""
        b = self.blocks.get(name)
        return bool(b)

    def rows(self, name: str = "Output_0") -> list[dict]:
        """배열 블록을 리스트로. 블록이 없으면 빈 리스트(0건). 객체 블록이면 1건짜리 리스트."""
        b = self.blocks.get(name)
        if b is None:
            return []
        return b if isinstance(b, list) else [b]

    def record(self, name: str = "Output_0") -> dict | None:
        """객체 블록을 dict 로. 없으면 None. 배열 블록이면 첫 건."""
        b = self.blocks.get(name)
        if isinstance(b, list):
            return b[0] if b else None
        return b or None

    def require(self, *names: str) -> "Result":
        """기대한 블록이 모두 있는지 확인하고 self 를 돌려준다. 없으면 UnexpectedResponse.

        ⚠️ 0건 조회(예: 보유 종목 없음)도 블록이 없을 수 있다. 0건이 정상인 API 에는 쓰지 말고
           `rows()` 가 빈 리스트인지 + `rsp_msg` 로 판단한다.
        """
        missing = [n for n in (names or ("Output_0",)) if not self.has(n)]
        if missing:
            raise UnexpectedResponse(self.path, missing, self.rsp_cd, self.rsp_msg)
        return self

    def frame(self, name: str = "Output_0"):
        """pandas DataFrame 으로(선택 의존성). pandas 가 없으면 ImportError."""
        import pandas as pd  # noqa: WPS433 — 선택 의존성
        return pd.DataFrame(self.rows(name))

    def __repr__(self) -> str:
        shape = {k: (len(v) if isinstance(v, list) else "obj") for k, v in self.blocks.items()}
        return f"<Result {self.path} pages={self.pages} blocks={shape} rsp_msg={self.rsp_msg!r}>"


def _merge(op: Operation, bodies: list[dict]) -> dict:
    """페이지들을 블록별로 합친다. 배열 = 이어 붙임, 객체 = 마지막으로 값이 있는 페이지.

    (국내 잔고처럼 합계가 '모두 조회한 뒤에' 오는 API 가 있어 객체는 마지막 값을 쓴다.)
    """
    merged: dict[str, Any] = {}
    for body in bodies:
        if not isinstance(body, dict):
            continue
        for key, val in body.items():
            if not key.startswith("Output") or val in (None, "", [], {}):
                continue
            spec_blk = op.blocks.get(key)
            types = spec_blk.types if spec_blk else {}
            is_array = (spec_blk.kind == "array") if spec_blk else isinstance(val, list)
            items = val if isinstance(val, list) else [val]
            items = [coerce_row(r, types) if isinstance(r, dict) else r for r in items]
            if is_array:
                merged.setdefault(key, []).extend(items)
            else:
                merged[key] = items[-1] if items else merged.get(key)
    return merged


# ---------------------------------------------------------------- 입력
def build_input(op: Operation, params: dict) -> dict:
    """None 을 빼고, 명세 타입이 string 인 숫자는 문자열로 바꾸고, 누락·오타를 호출 전에 막는다."""
    unknown = [k for k in params if k not in op.inputs]
    if unknown:
        raise InputError(f"{op.path}: 명세에 없는 입력 {unknown}. 가능한 입력: {list(op.inputs)}")
    out = {}
    for k, v in params.items():
        if v is None:
            continue
        if op.input_types.get(k) == "string" and isinstance(v, (int, float)) and not isinstance(v, bool):
            v = str(v)
        out[k] = v
    missing = [k for k in op.required if str(out.get(k, "")).strip() == ""]
    if missing:
        raise InputError(f"{op.path}({op.summary}): 필수 입력 누락 {missing}")
    return out


# ---------------------------------------------------------------- 호출
def _pages(path: str, input_0: dict, pages: int | None, timeout: int) -> list[dict]:
    limit = MAX_PAGES if pages is None else max(1, int(pages))
    if limit == 1:
        return [nhplug.call(path, input_0, timeout=timeout)]
    return list(nhplug.paginate(path, input_0, max_pages=limit, timeout=timeout))


def query(path: str, params: dict | None = None, *, pages: int | None = 1,
          timeout: int = 10, op: Operation | None = None) -> Result:
    """명세 기반 조회 1건.

    Args:
        path:   URI 경로(예: "/krstock/inquiry/v1/balance"). operationId 가 아니다.
        params: Input_0 필드. None 값은 보내지 않는다.
        pages:  연속조회 페이지 수. 1=첫 페이지만, None=끝까지(MAX_PAGES 상한).
    """
    op = op or _spec.get(path)
    if op.is_trading:
        raise ReadOnlyViolation(f"{path} 는 주문 API 입니다. nhquery 는 조회 전용입니다.")
    input_0 = build_input(op, dict(params or {}))

    base = get_base_url()
    env = current_env(base)
    target = base
    if env != "unknown" and env not in op.envs:
        route = (os.environ.get(QUOTE_ROUTE_VAR) or "live").strip().lower()
        if env == "mock" and "/quote/" in path and route == "live":
            target = _live_url_of(base)        # 시세는 계좌가 필요 없는 읽기 전용 → 운영으로
        else:
            raise EnvUnavailable(
                f"{path}({op.summary}) 는 명세상 {'/'.join(op.envs)} 환경에서만 제공됩니다. "
                f"현재 NHPLUG_BASE_URL={base} ({env})."
            )

    with _route_lock:
        if target != base:
            prev = os.environ.get("NHPLUG_BASE_URL")
            os.environ["NHPLUG_BASE_URL"] = target
            try:
                bodies = _pages(path, input_0, pages, timeout)
            finally:
                if prev is None:
                    os.environ.pop("NHPLUG_BASE_URL", None)
                else:
                    os.environ["NHPLUG_BASE_URL"] = prev
        else:
            bodies = _pages(path, input_0, pages, timeout)

    last = bodies[-1] if bodies else {}
    rsp_cd, rsp_msg = _client.status_of(last)
    return Result(path=path, summary=op.summary, rsp_cd=rsp_cd, rsp_msg=rsp_msg,
                  blocks=_merge(op, bodies), pages=len(bodies), raw=bodies,
                  env=current_env(target))


def call_op(path: str, pages: int | None, timeout: int, extra: dict | None, **params) -> Result:
    """이름 있는 래퍼들이 쓰는 얇은 진입점. extra 는 명세에 있는 선택 입력을 그대로 덧붙인다."""
    merged = dict(params)
    merged.update(extra or {})
    return query(path, merged, pages=pages, timeout=timeout)


def iter_paths(ops: Iterable[Operation]) -> list[str]:
    return sorted(o.path for o in ops)
