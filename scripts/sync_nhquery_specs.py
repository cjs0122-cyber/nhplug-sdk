"""nhquery 명세 사본(nhquery/specs/*.openapi.json)을 새 명세로 갈아 끼운다.

사용:
    python scripts/fetch_docs.py                       # docs/<domain>/openapi.json 로 받기
    python scripts/sync_nhquery_specs.py docs          # 또는 nhplug-mcp/specs 폴더
    python -m pytest tests/test_nhquery.py             # 새 조회 API 가 생겼으면 여기서 실패한다

<폴더>/<domain>.openapi.json (nhplug-mcp 형식) 과 <폴더>/<domain>/openapi.json (fetch_docs 형식)을 모두 찾는다.
"""
import shutil
import sys
from pathlib import Path

DOMAINS = ("krstock", "gbstock")
DEST = Path(__file__).resolve().parent.parent / "nhquery" / "specs"


def main(src: str) -> int:
    root = Path(src)
    done = 0
    for d in DOMAINS:
        for cand in (root / f"{d}.openapi.json", root / d / "openapi.json"):
            if cand.is_file():
                shutil.copyfile(cand, DEST / f"{d}.openapi.json")
                print(f"✅ {d}: {cand} → {DEST / f'{d}.openapi.json'}")
                done += 1
                break
        else:
            print(f"⚠️ {d}: {root} 에서 명세를 찾지 못했습니다")
    return 0 if done == len(DOMAINS) else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
