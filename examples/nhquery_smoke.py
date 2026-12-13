"""nhquery 실호출 점검 — **조회만** 한다(주문 없음).

nhquery 는 명세 기반 오프라인 테스트만 거쳤다. 이 스크립트로 실제 서버 응답의 형태를 한 번 확인한다.
각 단계의 rsp_msg 와 블록 크기를 출력하며, 실패해도 다음 단계로 넘어간다.

    python examples/nhquery_smoke.py            # .env 의 NHPLUG_BASE_URL 환경(모의 권장)
    python examples/nhquery_smoke.py --all      # 조회 API 38종 전부(호출 수가 많음, 초당 4회 스로틀)
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import nhquery as nq                               # noqa: E402
from nhquery import candles, gbstock, krstock      # noqa: E402


def step(label, fn):
    try:
        r = fn()
    except Exception as e:                        # noqa: BLE001 — 점검용: 원인만 보이고 계속
        print(f"❌ {label}: {type(e).__name__}: {e}")
        if os.environ.get("NHQUERY_DEBUG"):
            traceback.print_exc()
        return None
    if isinstance(r, nq.Result):
        shape = {k: (len(v) if isinstance(v, list) else "obj") for k, v in r.blocks.items()}
        print(f"• {label}: env={r.env} pages={r.pages} blocks={shape} rsp_msg={r.rsp_msg!r}")
    else:
        print(f"• {label}: {str(r)[:200]}")
    return r


def main():
    print(f"환경: {nq.current_env()}")
    accts = step("계좌 목록", nq.usable_accounts) or []
    act = os.environ.get("NHPLUG_DEFAULT_ACCOUNT") or (accts[0]["acct_no"] if accts else None)
    if act:
        os.environ["NHPLUG_DEFAULT_ACCOUNT"] = act
        print(f"  사용할 계좌: {act[:3]}*****{act[-2:]}")
    step("국내 잔고", lambda: krstock.balance())
    step("해외 잔고", lambda: gbstock.balance())
    step("국내 현재가 005930", lambda: krstock.current_price("005930"))
    step("국내 일봉 5개", lambda: candles.kr("005930", count=5))
    step("해외 일봉 5개", lambda: candles.gb("AAPL", count=5))

    if "--all" in sys.argv:
        from nhquery.common import today
        args = {"iem_cd": "005930", "start": "20261201", "orr_dt": today()}
        import inspect
        for mod, sym in ((krstock, "005930"), (gbstock, "AAPL")):
            for path, fn in mod.FUNCTIONS.items():
                params = inspect.signature(fn).parameters.values()
                pos = [dict(args, iem_cd=sym)[p.name] for p in params
                       if p.default is inspect.Parameter.empty and p.kind == p.POSITIONAL_OR_KEYWORD]
                step(path, lambda fn=fn, pos=pos: fn(*pos))


if __name__ == "__main__":
    main()
