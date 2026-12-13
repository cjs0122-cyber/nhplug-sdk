"""명세(openapi.json)에서 조회 API 메타데이터를 읽는다.

명세 사본: `nhquery/specs/*.openapi.json` — nhplug-mcp 저장소 `specs/` 와 같은 파일(명세 261015).
정본은 도메인(https://www.nhplug.com/openapi-docs/<domain>/openapi.json)이다. 명세가 개정되면
`python scripts/sync_nhquery_specs.py <새 openapi.json 폴더>` 로 사본을 갈아 끼운다.

여기서 꺼내는 것:
  - 입력 필드 목록과 필수 여부      → 호출 전 누락 검사
  - 응답 블록(Output_N)의 객체/배열 구분과 필드 타입 → 타입 정리
  - x-available-env(mock/live)       → 모의투자 서버에서 못 쓰는 API 사전 차단
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

SPEC_DIR = Path(__file__).resolve().parent / "specs"
DOMAINS = ("krstock", "gbstock")


def _strip(s: str) -> str:
    return s.strip().strip("'\"").strip()


@dataclass(frozen=True)
class Block:
    """응답 블록 하나(Output_0 …). kind 는 "object" | "array"."""
    name: str
    kind: str
    types: dict = field(default_factory=dict)          # 필드명 → "integer" | "number" | "string"
    descriptions: dict = field(default_factory=dict)   # 필드명 → 명세 설명


@dataclass(frozen=True)
class Operation:
    domain: str
    path: str
    operation_id: str
    summary: str
    is_trading: bool
    inputs: tuple = ()          # 입력 필드명(명세 순서)
    required: tuple = ()        # 필수 입력 필드명
    input_types: dict = field(default_factory=dict)
    blocks: dict = field(default_factory=dict)          # "Output_0" → Block
    envs: tuple = ("mock", "live")                      # x-available-env
    paginated: bool = False                             # cts 헤더 파라미터를 받는가


def _is_trading(path: str, tags) -> bool:
    # nhplug-mcp src/spec.ts isTradingOp 과 같은 기준: 경로 /order/ 또는 태그 '주문'.
    if "/order/" in path.lower():
        return True
    t = " ".join(tags or [])
    return "주문" in t or "(order)" in t.lower()


def _block(name: str, schema: dict) -> Block:
    kind = schema.get("type") or "object"
    props = (schema.get("items") or {}).get("properties", {}) if kind == "array" else schema.get("properties", {})
    types, descs = {}, {}
    for raw, d in (props or {}).items():
        k = _strip(raw)
        types[k] = (d or {}).get("type", "string")
        descs[k] = (d or {}).get("description", "")
    return Block(name=name, kind=kind, types=types, descriptions=descs)


@lru_cache(maxsize=None)
def operations() -> dict:
    """경로 → Operation. 국내·해외주식 명세 전체(주문 포함)."""
    ops: dict[str, Operation] = {}
    for domain in DOMAINS:
        doc = json.loads((SPEC_DIR / f"{domain}.openapi.json").read_text(encoding="utf-8"))
        for path, methods in (doc.get("paths") or {}).items():
            op = (methods or {}).get("post")
            if not op or "#" in path:
                continue
            body = (((op.get("requestBody") or {}).get("content") or {}).get("application/json") or {})
            i0 = ((body.get("schema") or {}).get("properties") or {}).get("Input_0") or {}
            props = i0.get("properties") or {}
            resp = ((((op.get("responses") or {}).get("200") or {}).get("content") or {})
                    .get("application/json") or {}).get("schema") or {}
            blocks = {k: _block(k, v) for k, v in (resp.get("properties") or {}).items()
                      if k.startswith("Output")}
            params = op.get("parameters") or []
            paginated = any("CtsHeader" in str(p.get("$ref", "")) or p.get("name") == "cts" for p in params)
            ops[path] = Operation(
                domain=domain,
                path=path,
                operation_id=op.get("operationId") or path,
                summary=op.get("summary") or "",
                is_trading=_is_trading(path, op.get("tags")),
                inputs=tuple(_strip(k) for k in props),
                required=tuple(_strip(k) for k in (i0.get("required") or [])),
                input_types={_strip(k): (v or {}).get("type", "string") for k, v in props.items()},
                blocks=blocks,
                envs=tuple(op.get("x-available-env") or ("mock", "live")),
                paginated=paginated,
            )
    return ops


def get(path: str) -> Operation:
    try:
        return operations()[path]
    except KeyError:
        raise KeyError(f"명세에 없는 경로입니다: {path}") from None


def inquiry_operations() -> list[Operation]:
    """주문을 뺀 조회·시세 API 전체."""
    return [o for o in operations().values() if not o.is_trading]


# ---- 플랫폼 공통 /n2/acctinfo — 자산군 명세에 없어서 직접 정의한다 ----
ACCTINFO = Operation(
    domain="common",
    path="/n2/acctinfo",
    operation_id="n2Acctinfo",
    summary="계좌 목록",
    is_trading=False,
    blocks={"Output_0": Block("Output_0", "array",
                              {"acct_no": "string", "acct_type": "string"},
                              {"acct_no": "계좌번호", "acct_type": "01.운영 02.운영(주문대리인) 03.모의투자"})},
)
