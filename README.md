# my_web

개인 일정·할 일 관리 앱. 백엔드 FastAPI + SQLite, 프론트엔드 React + Vite + TypeScript. 기준 시간대 Asia/Tokyo, 한국어·일본어.

## 의존성 명세

| 대상 | 파일 | 내용 |
| --- | --- | --- |
| Python | `requirements.in` | 직접 의존성 4종: fastapi 0.120.4 · uvicorn 0.38.0 · pytest 8.4.2 · httpx 0.28.1 |
| Python | `requirements.lock` | 해시 포함 완전 잠금 21종 (uv pip compile 생성) |
| Frontend | `frontend/package.json` | vite 6.4.1 · react/react-dom 19.2.1 · typescript 5.8.3 · @types/react 19.2.7 · @types/react-dom 19.2.3 |
| Frontend | `frontend/package-lock.json` | npm lockfileVersion 3, 71개 항목 전부 integrity 해시 포함 |

- `requirements.lock`은 **Linux x86_64 (manylinux_2_28) / Python 3.12** 대상으로 생성된 잠금 파일이다. 파일 헤더 주석은 원본 생성 명령(출처 기록)이며, 입력 파일은 이제 저장소 루트의 `requirements.in`이다.
- 검증 환경은 **macOS arm64 / Python 3.13** — 직접·전이 의존성 21종 버전이 잠금과 일치함을 확인했다. 플랫폼 의존 휠(pydantic-core 2.50.5)은 동일 버전의 macOS arm64 휠로 해석된다.
- 프론트엔드는 버전 업그레이드 없이 기존 검증에 사용된 package.json·package-lock.json을 재사용했다.
- 해시 검증 재현성 설치는 `pip install -r requirements.lock`으로 가능(해시는 멀티플랫폼 휠을 포함해 Linux 대상뿐 아니라 macOS arm64/Python 3.13에서도 검증됨).

## 설치·확인 (새 체크아웃)

Python (3.12+; 3.13 검증됨):

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.in   # 또는 해시 검증: -r requirements.lock
.venv/bin/python -m pytest tests/ -q
```

Frontend (Node 18+; v24.22.3 검증됨):

```bash
cd frontend
npm ci
npm ls --depth=0
```

참고: 프론트엔드 빌드 설정(index.html, vite.config.ts, tsconfig.json)은 이번 의존성 명세 작업 범위에 포함되지 않아 저장소에 없다. `npm ci`는 의존성 설치와 잠금 확인용이다.

## 지원 환경

- Python 3.12 (잠금 생성 대상) · 3.13 (macOS arm64 검증)
- Node.js 18+ (vite 6 요구: ^18 || ^20 || >=22) · npm 10+ (lockfileVersion 3)
- macOS arm64 (검증) · Linux x86_64 (잠금 대상)
