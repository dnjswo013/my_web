# my_web

개인 일정·할 일 관리 앱. 백엔드 FastAPI + SQLite, 프론트엔드 React + Vite + TypeScript. 기준 시간대 Asia/Tokyo, 한국어·일본어.

## 의존성 명세

| 대상 | 파일 | 내용 |
| --- | --- | --- |
| Python | `requirements.in` | 직접 의존성 6종: fastapi 0.120.4 · uvicorn 0.38.0 · pytest 8.4.2 · httpx 0.28.1 · pydantic 2.14.4 · starlette 0.49.3 (잠금 갱신용) |
| Python | `requirements.lock` | 해시 포함 완전 잠금 21종 (uv pip compile 생성, 설치 대상) |
| Frontend | `frontend/package.json` | vite 6.4.1 · react/react-dom 19.2.1 · typescript 5.8.3 · @types/react 19.2.7 · @types/react-dom 19.2.3 |
| Frontend | `frontend/package-lock.json` | npm lockfileVersion 3, 71개 항목 전부 integrity 해시 포함 |

- `requirements.lock`은 **Linux x86_64 (manylinux_2_28) / Python 3.12** 대상으로 생성된 잠금 파일이다. 헤더 주석은 재생성 명령이다.
- 검증 환경은 **macOS arm64 / Python 3.13** — 직접·전이 의존성 21종 버전이 잠금과 일치함을 확인했다. 플랫폼 의존 휠(pydantic-core 2.50.5)은 동일 버전의 macOS arm64 휠로 해석된다.
- 앱이 Pydantic v2와 Starlette를 직접 import하므로(`backend/app/items.py`·`models.py`·`dashboard.py`) `requirements.in`에 잠금 버전으로 명시했다.
- 프론트엔드는 버전 업그레이드 없이 기존 검증에 사용된 package.json·package-lock.json을 재사용했다.

## 설치·확인 (새 체크아웃)

Python (3.12+; 3.13 검증됨):

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements.lock
.venv/bin/python -m pytest tests/ -q
```

`requirements.in`은 잠금 갱신용이다. 핀을 변경하면 아래 명령으로 `requirements.lock`을 재생성한다.

```bash
uv pip compile requirements.in --python-platform x86_64-manylinux_2_28 --python-version 3.12 --generate-hashes --only-binary :all: -o requirements.lock
```

Frontend (Node `^18.0.0 || ^20.0.0 || >=22.0.0`, npm `>=8.0.0`):

```bash
cd frontend
npm ci
npm ls --depth=0
```

참고: 프론트엔드 빌드 설정(index.html, vite.config.ts, tsconfig.json)은 저장소에 없는 기존 제약이며 이번 의존성 명세 변경과 무관한 별도 작업이다. `npm ci`는 의존성 설치와 잠금 확인용이다.

### 데이터베이스 (SQLite)

앱은 SQLite 파일 하나를 사용한다. 경로는 환경 변수 `ITEM_DB`에서 읽고, 미지정 시 실행 디렉터리(현재 디렉터리)의 `items.db`가 사용된다. 새 DB는 첫 연결에서 자동으로 생성된다(테이블은 `CREATE TABLE IF NOT EXISTS`로 생성).

```bash
# 1) 저장소 밖의 쓰기 가능한 디렉터리를 만들고 절대 경로를 지정
mkdir -p "$HOME/my-web-data"
export ITEM_DB="$HOME/my-web-data/items.db"

# 2) 저장소 루트에서 앱을 시작 (포트 8000, 점유 시 변경)
.venv/bin/python -m uvicorn backend.app.items:app --port 8000

# 3) 첫 API 요청에서 DB 파일이 생성된다
curl -s http://127.0.0.1:8000/api/todos
```

생성된 테이블 확인:

```bash
sqlite3 "$ITEM_DB" ".tables"
# sqlite3 CLI가 없는 환경
.venv/bin/python - <<'PY'
import os, sqlite3
conn = sqlite3.connect(os.environ.get("ITEM_DB", "items.db"))
print([r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")])
PY
```

예상 테이블: `categories`, `events`, `todos`, `_migration_log`, `_migrated_item_ids` (신규 스키마, `backend/app/db.py`). 레거시 `items` 테이블은 레거시 `/api/items` 요청 첫 사용 시 생성된다(`backend/app/items.py`). AUTOINCREMENT로 인해 SQLite 내부 테이블 `sqlite_sequence`가 함께 보일 수 있다.

**레거시 `items → todos` 이전**: 기존 DB 백업과 별도 운영 승인 후에만 실행한다. 승인 없이 운영 DB에 실행하지 않는다.

저장소 루트에서 실행한다.

```bash
ITEM_DB="<기존 items.db 절대 경로>" .venv/bin/python -m backend.app.migrate_items
```

상세 동작(미지정·파일 부재 시 중단, 단일 트랜잭션, 재실행 no-op)은 `backend/app/migrate_items.py`를 참고한다.

## 지원 환경

- Python 3.12 (잠금 생성 대상) · 3.13 (macOS arm64 검증)
- Node.js `^18.0.0 || ^20.0.0 || >=22.0.0` (잠긴 vite 6.4.1 engines) · npm `>=8.0.0` (잠긴 rollup 4.70.0 engines; lockfileVersion 3은 npm v7+ 호환)
- 실제 검증 조합: Node v24.22.3 + npm 12.2.3 (macOS arm64, 2026-12-07)
- macOS arm64 (검증) · Linux x86_64 (잠금 대상)
