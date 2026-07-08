# 01. 프로젝트 개요

## 1.1 목적

`AI Requirements TUI`는 여러 AI 인격(persona)과 검색 결과를 활용해 **프로그램 개발용 요구사항 후보를 자동 생성**하고, 사용자가 채택/제외 여부를 결정한 뒤 **Markdown 요구사항 문서**를 작성하는 Python 터미널 애플리케이션입니다.

핵심 가치:
- 단일 터미널 화면에서 진행 단계(Pipeline), 대화/후보 목록, 참여자/파일 정보, 이벤트, 명령 입력을 동시에 확인
- 어느 화면에서든 `?` 또는 `/` 입력으로 상황에 맞는 도움말 제공
- 외부 패키지 없이 표준 라이브러리만으로 동작

## 1.2 실행 방법

```powershell
cd C:\Users\siwon\Documents\Codex\2026-07-07\new-chat\outputs\requirements_ai_tui
python -m requirements_tui
```

진입점:
- [`requirements_tui/__main__.py`](../requirements_tui/__main__.py:1) → [`app.main()`](../requirements_tui/app.py:455)

## 1.3 폴더 구조

```
requirements_ai_tui/
├── .env                    # AI provider / 검색 API 키 (git 비추적 권장)
├── config.ini              # 활성 모드·인격 세트 저장
├── README.md               # 사용자 안내
├── docs/                   # 생성된 요구사항 문서 (requirements-*.md)
├── logs/                   # 대화 로그 자동 저장 (chat-*.md)
├── modes/                  # 상세 모드 정의 (ini)
│   ├── brainstorm.ini
│   ├── free_chat.ini
│   ├── requirements.ini
│   └── risk_review.ini
├── personas/               # AI 인격 정의 (ini, 13종)
│   ├── product_owner.ini
│   └── ...
└── requirements_tui/       # 메인 패키지
    ├── __init__.py
    ├── __main__.py         # 진입점
    ├── app.py              # 메인 흐름/화면 컨트롤러
    ├── agents.py           # AI 호출 (OpenAI 호환) + 폴백
    ├── config.py           # ini 설정 로드/저장
    ├── document.py         # Markdown 문서 생성
    ├── models.py           # 데이터 모델 및 병합 로직
    ├── search.py           # SerpAPI / 오프라인 폴백 검색
    └── ui.py               # ANSI 기반 TUI 렌더링
```

## 1.4 두 가지 워크플로

시작 시 큰 진행 방식 선택:

| 번호 | 방식 | 설명 |
|---|---|---|
| 1 | **현재 방식 (batch)** | 검색 컨텍스트와 여러 인격의 답변을 한 번에 생성한 뒤 후보 검토 |
| 2 | **이어지는 대화 (chat)** | AI 인격들과 대화방에서 계속 이야기하다가 필요 시점에 후보 추출 |

이어지는 대화에서만 `free_chat` 모드 사용 가능.

## 1.5 상세 모드

`modes/*.ini`에서 읽어오는 4종:

| 모드 키 | 이름 | 용도 |
|---|---|---|
| `requirements` | 요구사항 정리 | 구현 가능한 요구사항 후보 작성 |
| `brainstorm` | 아이디어/브레인스토밍 | 아이디어 발산 |
| `risk_review` | 리스크 검토 | 실패 가능성·영향도 검토 |
| `free_chat` | 자유 대화 | chat 흐름 전용, 자유로운 대화 |

## 1.6 기술 습

- **언어**: Python 3.10+ (dataclass slots, `str | None` 문법 등 사용)
- **외부 의존성**: 없음 (표준 라이브러리만 사용)
- **AI 백엔드**: OpenAI 호환 API
  - `local`: 로컬 vLLM 서버 (Qwen 계열 권장)
  - `openai`: OpenAI 공식 API
  - `demo`: 폴백 템플릿 (API 키 불필요)
- **검색**: SerpAPI (키 없으면 오프라인 템플릿)
- **TUI**: ANSI escape 직접 제어, 동아시아 문자 폭 보정
