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

## 지원 환경

- Python 3.12 (잠금 생성 대상) · 3.13 (macOS arm64 검증)
- Node.js `^18.0.0 || ^20.0.0 || >=22.0.0` (잠긴 vite 6.4.1 engines) · npm `>=8.0.0` (잠긴 rollup 4.70.0 engines; lockfileVersion 3은 npm v7+ 호환)
- 실제 검증 조합: Node v24.22.3 + npm 12.2.3 (macOS arm64, 2026-12-07)
- macOS arm64 (검증) · Linux x86_64 (잠금 대상)
