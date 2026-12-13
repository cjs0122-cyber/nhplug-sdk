# nhquery — 조회 전용 래퍼 (이 포크에서 추가)

`nhplug`(공식 SDK) 위에 얹은 **조회 전용** 패키지입니다. 명세(API명세서 261015)의 국내·해외주식
조회·시세 API **38종 전부**와 계좌 목록(`/n2/acctinfo`)을 이름 있는 함수로 감쌌습니다.
주문 API 는 없고, `nhquery.query()` 도 주문 경로(`/order/`)를 호출 전에 거부합니다.

> ⚠️ **실호출 미검증.** 개발 환경에서 `*.nhplug.com` 접속이 막혀 있어, 테스트는 명세 스키마로 만든
> 가짜 응답으로만 했습니다(`tests/test_nhquery.py`). 첫 실사용 때 아래 「실호출 점검」을 먼저 돌려 주세요.

## 무엇을 더해 주나 (원시 `nhplug.call()` 대비)

| 기능 | 내용 |
|---|---|
| 이름 있는 함수 | 경로·필수 입력·안전한 기본값(정규장 `Y`/`1`, 시세 `KRX`)을 함수가 채움 |
| 입력 검사 | 필수 누락·명세에 없는 필드(오타, 폐지된 `shrn_iscd` 등)를 **호출 전에** `InputError` |
| 연속조회 | `pages=None` 이면 끝까지 받아 배열 블록은 이어 붙이고, 합계(객체) 블록은 마지막 값 사용 |
| 타입 정리 | 명세가 integer/number 인 필드를 `"1,234"` → `1234` 처럼 숫자로 |
| 환경 처리 | 시세 API 는 명세상 **운영 전용** → 모의투자 설정이어도 시세만 운영 서버로 보냄(읽기 전용) |
| 캔들 정리 | `nhquery.candles` 가 세 가지 기간별 API 를 같은 OHLCV(오래된→최신)로 맞춤 |

🔴 `nhplug` 와 같은 원칙: `rsp_cd` 로 성공/실패를 **판정하지 않습니다.** HTTP 200 이면 `Result` 로 오고,
`rsp_msg` 는 서버 문장 그대로입니다. 기대한 블록이 왔는지는 `Result.require()` 로 확인합니다.

## 사용

```python
import nhquery as nq
from nhquery import krstock, gbstock, candles

print(nq.current_env())                 # 'mock' | 'live'
print(nq.usable_accounts())             # 현재 환경에 맞는 계좌(03=모의, 01·02=운영)

r = krstock.balance()                   # act_no 생략 → .env 의 NHPLUG_DEFAULT_ACCOUNT
print(r.rsp_msg)                        # 서버 메시지 그대로
summary = r.record("Output_0")          # 예수금·총평가 등 (int/float)
for h in r.rows("Output_1"):            # 보유 종목
    print(h["iem_nm"], h["itg_bnc_qty"])

price = krstock.current_price("005930").require().record()["stck_prpr"]

bars = candles.kr("005930", count=200)              # 국내 일봉
us   = candles.gb("AAPL", gubun=gbstock.DAY)        # 해외 일봉 (gubun 코드가 국내와 다름!)
df   = candles.to_frame(bars)                       # pandas 있으면 DataFrame
```

`Result` 속성: `rsp_cd` · `rsp_msg` · `blocks` · `pages` · `raw`(페이지별 원본) · `env` /
메서드: `rows(블록)` · `record(블록)` · `has(블록)` · `require(*블록)` · `frame(블록)`.

모든 함수는 `extra={...}` 로 명세의 나머지 선택 입력을 넘길 수 있고, `timeout` 을 받습니다.
목록형 함수는 `pages`(1=첫 페이지, None=끝까지, 상한 100)를 받습니다.

## 설정 (.env)

| 변수 | 의미 |
|---|---|
| `NHPLUG_APP_KEY` / `NHPLUG_APP_SECRET` | 필수(nhplug 와 동일). 커밋 금지 |
| `NHPLUG_BASE_URL` | 모의 `https://moapi.nhplug.com:8443` / 운영 `https://api.nhplug.com:8443` |
| `NHPLUG_DEFAULT_ACCOUNT` | `act_no` 생략 시 쓸 계좌(nhplug-mcp 와 같은 변수) |
| `NHQUERY_QUOTE_ROUTE` | `live`(기본) 모의 설정에서도 시세는 운영으로 / `off` 돌리지 않고 `EnvUnavailable` |

## 함수 목록 (명세 경로와 1:1)

| 함수 | API | 경로 | 명세상 환경 |
|---|---|---|---|
| `nhquery.account_list()` · `accounts()` · `usable_accounts()` | 계좌 목록 | `/n2/acctinfo` | 모의·운영 |
| `krstock.daily_order_execution()` | 주식일별주문체결조회 | `/krstock/inquiry/v1/dailyOrderExecution` | 모의·운영 |
| `krstock.balance()` | 주식잔고조회 | `/krstock/inquiry/v1/balance` | 모의·운영 |
| `krstock.buyable_quantity()` | 매수가능수량조회 | `/krstock/inquiry/v1/buyableQuantity` | 모의·운영 |
| `krstock.sellable_quantity()` | 매도가능수량조회 | `/krstock/inquiry/v1/sellableQuantity` | 모의·운영 |
| `krstock.short_sellable_quantity()` | 대주가능종목수량조회 | `/krstock/inquiry/v1/shortSellableQuantity` | 모의·운영 |
| `krstock.reserved_orders()` | 주식예약주문조회 | `/krstock/inquiry/v1/reservedInquiry` | 운영만 |
| `krstock.realized_pnl()` | 주식잔고조회_실현손익 | `/krstock/inquiry/v1/realizedPnl` | 모의·운영 |
| `krstock.asset_status()` | 투자계좌자산현황조회 | `/krstock/inquiry/v1/assetStatus` | 모의·운영 |
| `krstock.daily_pnl()` | 실현손익일별합산조회 | `/krstock/inquiry/v1/dailyPnl` | 모의·운영 |
| `krstock.trading_pnl()` | 종목별실현손익현황조회 | `/krstock/inquiry/v1/tradingPnl` | 모의·운영 |
| `krstock.daily_trading_pnl()` | 종목별실현손익일별매매내역조회 | `/krstock/inquiry/v1/dailyTradingPnl` | 모의·운영 |
| `krstock.integrated_margin()` | 주식통합증거금 현황 | `/krstock/inquiry/v1/integratedMargin` | 운영만 |
| `krstock.rights_held()` | 기간별계좌권리현황조회보유 | `/krstock/inquiry/v1/rightsHeld` | 운영만 |
| `krstock.rights_scheduled()` | 기간별계좌권리현황조회예정 | `/krstock/inquiry/v1/rightsScheduled` | 운영만 |
| `krstock.current_price()` | 주식현재가 시세 | `/krstock/quote/v1/currentPrice` | 운영만 |
| `krstock.current_execution()` | 주식현재가 당일시간대별체결 | `/krstock/quote/v1/currentExecution` | 운영만 |
| `krstock.current_daily()` | 주식현재가 일자별 | `/krstock/quote/v1/currentDaily` | 운영만 |
| `krstock.current_investor()` | 주식현재가 투자자 | `/krstock/quote/v1/currentInvestor` | 운영만 |
| `krstock.period()` | 국내주식기간별시세(일/주/월/년) | `/krstock/quote/v1/period` | 운영만 |
| `krstock.after_hours_current()` | 국내주식 시간외현재가 | `/krstock/quote/v1/afterHoursCurrent` | 운영만 |
| `krstock.after_hours_daily()` | 주식현재가 시간외일자별주가 | `/krstock/quote/v1/currentAfterHoursDaily` | 운영만 |
| `krstock.after_hours_execution()` | 주식현재가 시간외시간별체결 | `/krstock/quote/v1/currentAfterHoursExecution` | 운영만 |
| `krstock.after_hours_expected()` | 주식현재가 시간외시간별예상 | `/krstock/quote/v1/afterHoursExpected` | 운영만 |
| `krstock.etf_current()` | ETF/ETN 현재가 | `/krstock/quote/v1/etfCurrent` | 운영만 |
| `krstock.etf_components()` | ETF 구성종목시세 | `/krstock/quote/v1/etfComponents` | 운영만 |
| `gbstock.buyable_amount()` | 해외주식 매수가능금액·수량 / 매도가능수량 조회 | `/gbstock/inquiry/v1/buyableAmount` | 모의·운영 |
| `gbstock.order_executions()` | 해외주식 주문체결내역 | `/gbstock/inquiry/v1/unexecuted` | 모의·운영 |
| `gbstock.balance()` | 해외주식 잔고 | `/gbstock/inquiry/v1/balance` | 모의·운영 |
| `gbstock.reserved_orders()` | 해외주식 예약주문조회 | `/gbstock/inquiry/v1/reservedInquiry` | 모의·운영 |
| `gbstock.stop_reserved_orders()` | 해외주식 STOP예약주문조회 | `/gbstock/inquiry/v1/stopReservedInquiry` | 모의·운영 |
| `gbstock.daily_transactions()` | 해외주식 일별거래내역 | `/gbstock/inquiry/v1/dailyTransaction` | 모의·운영 |
| `gbstock.period_pnl()` | 해외주식 기간손익 | `/gbstock/inquiry/v1/periodPnl` | 모의·운영 |
| `gbstock.period_pnl_detail()` | 해외주식 기간손익 상세 | `/gbstock/inquiry/v1/periodPnlDetail` | 모의·운영 |
| `gbstock.margin()` | 해외증거금 통화별조회 | `/gbstock/inquiry/v1/margin` | 모의·운영 |
| `gbstock.current_price()` | 해외주식 현재가상세 | `/gbstock/quote/v1/current` | 운영만 |
| `gbstock.execution_trend()` | 해외주식 체결추이 | `/gbstock/quote/v1/executionTrend` | 운영만 |
| `gbstock.period()` | 해외주식 기간별시세(개별종목) | `/gbstock/quote/v1/period` | 운영만 |
| `gbstock.index_fx_period()` | 해외주식 기간별시세(지수·환율) | `/gbstock/quote/v1/symbolIndexFxPeriod` | 운영만 |
| `gbstock.sellable_quantity()` | 해외 매도가능수량 (= buyableAmount `pcs_dit=3`) | `/gbstock/inquiry/v1/buyableAmount` | 모의·운영 |

"운영만" 인 **계좌** 조회(국내 예약주문·통합증거금·권리현황)는 모의 설정에서 호출하면 `EnvUnavailable` 입니다.

## 주의 (명세·AGENTS.md 근거)

- **주기 코드가 API 마다 다릅니다**: 국내 `period` 1.일 2.주 3.월 4.년 / 해외 `period` 3.일 4.주 5.월 /
  해외 지수·환율 1.일 2.주 3.월. 상수(`krstock.DAY`, `gbstock.DAY`, `gbstock.IDX_DAY`)를 쓰세요.
- 국내 `market_cd=UNT` + 정규장은 2026-09-14 이후 데이터만 옵니다(실측 2026-11-10) → 시세 기본값은 `KRX`.
- 국내 기간별·지수 기간별은 명세상 값이 **문자열**이라 `Result` 에서는 문자열 그대로이고, `candles` 가 숫자로 바꿉니다.
- 응답 블록은 데이터가 있을 때만 옵니다. 0건과 오류는 `rsp_msg` 로 구분하세요.

## 실호출 점검 (처음 한 번)

```bash
python examples/nhquery_smoke.py          # 계좌 → 잔고 → 현재가 → 일봉을 조회만 하고 결과 형태를 출력
```

## 명세 갱신

```bash
python scripts/fetch_docs.py && python scripts/sync_nhquery_specs.py docs
python -m pytest tests/test_nhquery.py     # 새 조회 API 가 생기면 '범위' 테스트가 실패해 알려 줌
```
