"""nhquery(조회 전용 래퍼) 오프라인 테스트 — 명세 기반.

네트워크를 타지 않는다. `requests.post` 를 가짜 서버로 바꾸고, 응답은 **명세 스키마로 만든 표본**이다.
⚠️ 그래서 이 테스트가 보증하는 것은 "명세대로 요청을 만들고 명세대로 응답을 정리한다"까지다.
   실제 서버 응답과의 일치는 실호출로 따로 확인해야 한다.

실행:  python -m pytest tests/test_nhquery.py -q     (또는 python tests/test_nhquery.py)
"""
import inspect
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("NHPLUG_APP_KEY", "test-key")
os.environ.setdefault("NHPLUG_APP_SECRET", "test-secret")
os.environ["NHPLUG_RATE_LIMIT"] = "0"
os.environ["NHPLUG_TOKEN_CACHE"] = "0"

from nhplug import client                                     # noqa: E402
import nhquery as nq                                          # noqa: E402
from nhquery import _core, _spec, candles, gbstock, krstock   # noqa: E402

LIVE = "https://api.nhplug.com:8443"
MOCK = "https://moapi.nhplug.com:8443"
ACCT = "12345678901"


class FakeRes:
    ok = True
    status_code = 200

    def __init__(self, body, headers=None):
        self._body, self.headers, self.text = body, headers or {}, json.dumps(body, ensure_ascii=False)

    def json(self):
        return self._body


def install(pages):
    """pages = [(body, headers), ...] 순서대로 응답. 보낸 요청을 기록한다."""
    state = {"i": 0, "sent": []}

    def fake_post(url, headers=None, data=None, timeout=None):
        state["sent"].append({"url": url, "headers": headers or {}, "body": json.loads(data)})
        body, hdrs = pages[min(state["i"], len(pages) - 1)]
        state["i"] += 1
        return FakeRes(body, hdrs)

    client.requests.post = fake_post
    client.get_token = lambda force=False: "TOKEN"
    return state


def sample_body(op, n_rows=2):
    """명세 스키마로 응답 표본을 만든다. 숫자 필드는 일부러 '1,234' 같은 문자열로 넣는다."""
    body = {"rsp_cd": "00000", "rsp_msg": "조회가 완료되었습니다."}
    for name, blk in op.blocks.items():
        def row(i):
            r = {}
            for f, t in blk.types.items():
                r[f] = {"integer": f"{1234 + i:,}", "number": f" +12.5{i} "}.get(t, f" v{i} ")
            return r
        body[name] = [row(i) for i in range(n_rows)] if blk.kind == "array" else row(0)
    return body


def env(**kw):
    os.environ["NHPLUG_BASE_URL"] = kw.get("base", LIVE)
    os.environ["NHPLUG_DEFAULT_ACCOUNT"] = ACCT
    os.environ.pop(_core.QUOTE_ROUTE_VAR, None)


ARGS = {"iem_cd": "005930", "start": "2026-12-01", "orr_dt": "20261211"}


def call_minimal(fn):
    sig = inspect.signature(fn)
    args = [ARGS[p.name] for p in sig.parameters.values()
            if p.default is inspect.Parameter.empty and p.kind == p.POSITIONAL_OR_KEYWORD]
    kwargs = {"pages": 1} if "pages" in sig.parameters else {}
    return fn(*args, **kwargs)


ALL_FUNCS = {**krstock.FUNCTIONS, **gbstock.FUNCTIONS}


# ---------------------------------------------------------------- ① 범위
def test_every_inquiry_api_is_wrapped():
    spec_paths = {o.path for o in _spec.inquiry_operations()}
    assert len(spec_paths) == 38
    assert spec_paths == set(ALL_FUNCS), (spec_paths ^ set(ALL_FUNCS))


def test_no_order_api_is_wrapped():
    for path in ALL_FUNCS:
        assert not _spec.get(path).is_trading, path
        assert "/order/" not in path


# ---------------------------------------------------------------- ② 요청이 명세를 지키는가 + 응답 타입 정리
def test_each_wrapper_sends_spec_valid_input_and_coerces_types():
    env()
    for path, fn in ALL_FUNCS.items():
        op = _spec.get(path)
        st = install([(sample_body(op), {})])
        res = call_minimal(fn)
        sent = st["sent"][0]
        assert sent["url"] == LIVE + path, (path, sent["url"])
        i0 = sent["body"]["Input_0"]
        assert set(i0) <= set(op.inputs), (path, set(i0) - set(op.inputs))
        missing = [k for k in op.required if str(i0.get(k, "")).strip() == ""]
        assert not missing, (path, missing)
        for k, v in i0.items():                              # 명세가 string 이면 문자열로 보낸다
            if op.input_types.get(k) == "string":
                assert isinstance(v, str), (path, k, v)
        assert isinstance(res, nq.Result) and res.rsp_msg == "조회가 완료되었습니다."
        for name, blk in op.blocks.items():
            rows = res.rows(name)
            assert rows, (path, name)
            for f, t in blk.types.items():
                v = rows[0][f]
                if t == "integer":
                    assert v == 1234 and isinstance(v, int), (path, name, f, v)
                elif t == "number":
                    assert isinstance(v, float) and abs(v - 12.50) < 1e-9, (path, name, f, v)
                else:
                    assert v == "v0", (path, name, f, v)


def test_account_defaults_and_explicit_override():
    env()
    st = install([(sample_body(_spec.get("/krstock/inquiry/v1/balance")), {})])
    krstock.balance(pages=1)
    assert st["sent"][0]["body"]["Input_0"]["act_no"] == ACCT
    krstock.balance("99999999999", pages=1)
    assert st["sent"][1]["body"]["Input_0"]["act_no"] == "99999999999"
    os.environ.pop("NHPLUG_DEFAULT_ACCOUNT")
    try:
        krstock.balance()
        assert False, "계좌 없이 호출되면 안 된다"
    except nq.InputError:
        pass
    assert len(st["sent"]) == 2


def test_required_regular_session_params_present():
    """AGENTS.md: view_main_yn·aly_qut_cd 는 빠뜨리면 실패하는 필수값 — 기본값이 정규장인지."""
    env()
    st = install([({"rsp_cd": "0", "rsp_msg": "ok"}, {})])
    krstock.balance(pages=1); krstock.asset_status(pages=1); krstock.realized_pnl(pages=1)
    krstock.period("005930"); krstock.current_daily("005930"); krstock.current_execution("005930")
    sent = [s["body"]["Input_0"] for s in st["sent"]]
    assert all(s["aly_qut_cd"] == "1" for s in sent[:3])
    assert all(s["view_main_yn"] == "Y" for s in sent[3:])
    assert all(s["market_cd"] == "KRX" for s in sent[3:])        # UNT+정규장 과거데이터 함정 회피


# ---------------------------------------------------------------- ③ 안전장치
def test_order_paths_are_refused_before_any_http():
    env()
    st = install([({"rsp_cd": "0"}, {})])
    for path in ("/krstock/order/v1/cashBuy", "/gbstock/order/v1/buy", "/krstock/order/v1/cancel"):
        try:
            nq.query(path, {"act_no": ACCT})
            assert False, path
        except nq.ReadOnlyViolation:
            pass
    assert st["sent"] == []


def test_missing_required_and_unknown_fields_are_refused():
    env()
    st = install([({"rsp_cd": "0"}, {})])
    for bad in ({"iem_cd": "005930"},                                    # market_cd 누락
                {"iem_cd": "005930", "market_cd": "KRX", "shrn_iscd": "x"}):  # 폐지된 필드명(오타 방지)
        try:
            nq.query("/krstock/quote/v1/currentPrice", bad)
            assert False, bad
        except nq.InputError:
            pass
    assert st["sent"] == []


# ---------------------------------------------------------------- ④ 판정하지 않는다 / 형태 확인
def test_no_rsp_cd_judgment_and_require():
    env()
    install([({"rsp_cd": "99999", "rsp_msg": "조회할 내용이 없습니다."}, {})])
    r = krstock.current_price("005930")              # rsp_cd 가 무엇이든 예외 없이 Result
    assert r.rsp_cd == "99999" and r.rows() == [] and r.record() is None
    try:
        r.require("Output_0")
        assert False
    except nq.UnexpectedResponse as e:
        assert e.rsp_msg == "조회할 내용이 없습니다." and "Output_0" in str(e)
    install([({"rsp_cd": "12345", "rsp_msg": "정상", "Output_0": {"stck_prpr": "70000"}}, {})])
    assert krstock.current_price("005930").require().record()["stck_prpr"] == 70000   # 명세 integer → int


def test_source_has_no_rsp_cd_comparison():
    """AGENTS.md: rsp_cd 값 비교로 판정하는 코드를 만들지 말 것."""
    import re
    src = "".join(p.read_text(encoding="utf-8") for p in Path(nq.__file__).parent.glob("*.py"))
    assert not re.search(r"rsp_cd\s*(==|!=|in\s)", src)


# ---------------------------------------------------------------- ⑤ 연속조회 합치기
def test_pagination_merges_arrays_and_keeps_last_summary():
    env()
    st = install([
        ({"rsp_cd": "a", "rsp_msg": "다음", "Output_0": {"dca": "100"},
          "Output_1": [{"iem_cd": "005930", "itg_bnc_qty": "10"}]}, {"cts": "K1", "cts_flag": "Y"}),
        ({"rsp_cd": "b", "rsp_msg": "완료", "Output_0": {"dca": "1,000", "tot_eal_amt": "5000"},
          "Output_1": [{"iem_cd": "000660", "itg_bnc_qty": "3"}]}, {"cts_flag": "N"}),
    ])
    r = krstock.balance()                             # 기본 pages=None → 끝까지
    assert r.pages == 2 and len(st["sent"]) == 2
    assert st["sent"][1]["headers"].get("cts") == "K1"
    assert [x["iem_cd"] for x in r.rows("Output_1")] == ["005930", "000660"]
    assert r.record("Output_0") == {"dca": 1000, "tot_eal_amt": 5000}
    assert r.rsp_msg == "완료"


# ---------------------------------------------------------------- ⑥ 모의/운영 환경
def test_mock_env_routes_quotes_to_live_and_restores():
    env(base=MOCK)
    st = install([({"rsp_cd": "0", "rsp_msg": "ok", "Output_0": {"stck_prpr": "1"}}, {})])
    r = krstock.current_price("005930")
    assert st["sent"][0]["url"].startswith(LIVE) and r.env == "live"
    assert os.environ["NHPLUG_BASE_URL"] == MOCK                   # 원래 설정 복구
    krstock.balance(pages=1)                                        # 계좌 조회는 모의 서버 그대로
    assert st["sent"][1]["url"].startswith(MOCK)


def test_mock_env_refuses_live_only_account_apis():
    env(base=MOCK)
    st = install([({"rsp_cd": "0"}, {})])
    for fn in (krstock.integrated_margin, krstock.rights_held, krstock.rights_scheduled, krstock.reserved_orders):
        try:
            fn()
            assert False, fn.__name__
        except nq.EnvUnavailable:
            pass
    os.environ[_core.QUOTE_ROUTE_VAR] = "off"
    try:
        krstock.current_price("005930")
        assert False
    except nq.EnvUnavailable:
        pass
    assert st["sent"] == []


# ---------------------------------------------------------------- ⑦ 주기 코드 / 캔들
def test_period_codes_differ_by_api():
    assert (krstock.DAY, krstock.WEEK, krstock.MONTH) == ("1", "2", "3")
    assert (gbstock.DAY, gbstock.WEEK, gbstock.MONTH) == ("3", "4", "5")
    assert (gbstock.IDX_DAY, gbstock.IDX_WEEK, gbstock.IDX_MONTH) == ("1", "2", "3")
    env()
    st = install([({"rsp_cd": "0"}, {})])
    gbstock.period("AAPL"); gbstock.index_fx_period(".DJI"); krstock.period("005930")
    assert [s["body"]["Input_0"]["gubun"] for s in st["sent"]] == ["3", "1", "1"]


def test_candles_kr_strings_sorted_and_deduped():
    env()
    install([({"rsp_cd": "0", "Output_1": [
        {"bsop_date": "20261211", "bsop_time": "", "stck_oprc": "100", "stck_hgpr": "110",
         "stck_lwpr": "90", "stck_prpr": "105", "vol": "1,000", "tr_pbmn": "105000"},
        {"bsop_date": "20261210", "bsop_time": "", "stck_oprc": "95", "stck_hgpr": "101",
         "stck_lwpr": "94", "stck_prpr": "100", "vol": "800", "tr_pbmn": "80000"},
        {"bsop_date": "20261210", "bsop_time": "", "stck_oprc": "95", "stck_hgpr": "101",
         "stck_lwpr": "94", "stck_prpr": "100", "vol": "800", "tr_pbmn": "80000"},
    ]}, {})])
    bars = candles.kr("005930")
    assert [b.date for b in bars] == ["20261210", "20261211"]
    assert bars[-1].close == 105 and bars[-1].volume == 1000 and isinstance(bars[-1].close, int)


def test_candles_gb_numbers_and_current_daily_short_date():
    env()
    install([({"rsp_cd": "0", "Output_1": [
        {"trade_date": "20261211", "trade_time": "160000", "open_prc": 190.5, "high": 192.0,
         "low": 189.1, "close_prc": 191.25, "movolume": 1000, "movalue": 191250.0},
    ]}, {})])
    b = candles.gb("AAPL")[0]
    assert (b.open, b.close, b.volume) == (190.5, 191.25, 1000)
    install([({"rsp_cd": "0", "Output_0": [
        {"bsop_date": "26/12/11", "stck_oprc": "1", "stck_hgpr": "2", "stck_lwpr": "1",
         "stck_clpr": "2", "acml_vol": "5", "acml_tr_pbmn": "10"}]}, {})])
    assert candles.from_result(krstock.current_daily("005930"))[0].date == "20261211"


def test_accounts_env_filter():
    env(base=MOCK)
    install([({"rsp_cd": "0", "Output_0": [{"acct_no": "1", "acct_type": "01"},
                                           {"acct_no": "3", "acct_type": "03"}]}, {})])
    assert [a["acct_no"] for a in nq.usable_accounts()] == ["3"]


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"  ✅ {name}")
            except Exception as e:                   # noqa: BLE001
                fails += 1
                print(f"  ❌ {name}: {e!r}")
    sys.exit(1 if fails else 0)
