# AI Requirements TUI

여러 AI 인격이 하나의 주제를 각자 검토하고, 사용자가 최종 항목을 골라 문서를 만드는 TUI 프로그램입니다.

요구사항 정리뿐 아니라 브레인스토밍, 리스크 검토처럼 다른 목적의 작업도 할 수 있습니다. 시작할 때 `modes` 폴더에 정의된 작업 모드를 고르고, 각 모드에 맞는 기본 인격 세트가 자동으로 선택됩니다.

어느 화면에서든 `?`를 입력하면 현재 단계에 맞는 도움말이 표시됩니다.

## 실행

```powershell
cd C:\Users\siwon\Documents\Codex\2026-07-07\new-chat\outputs\requirements_ai_tui
python -m requirements_tui
```

## 샘플 흐름

예시 주제:

```text
사내 문서 검색과 요약을 도와주는 AI 업무 지원 도구
```

1. `Mode` 화면에서 작업 모드를 고릅니다.
2. 요구사항 정리는 그대로 `s`를 입력합니다.
3. 브레인스토밍은 `1`을 입력한 뒤 `s`를 입력합니다.
4. `Persona Set` 화면에서 모드별 기본 인격을 확인합니다.
5. 그대로 쓰려면 `s`를 입력합니다.
6. `Topic` 화면에서 예시 주제를 입력합니다.
7. 검색 컨텍스트를 확인하고 `Enter`를 누릅니다.
8. AI 인격별 후보 생성을 기다립니다.
9. `Review` 화면에서 항목을 채택하거나 제외합니다.
10. `s`를 입력하면 Markdown 문서가 저장됩니다.

결과 파일:

```text
docs/requirements-YYYYMMDD-HHMMSS.md
```

## 기본 모드와 기본 인격 세트

모드는 `modes` 폴더의 `.ini` 파일로 관리합니다.

- `requirements`: 요구사항 정리
- `brainstorm`: 브레인스토밍
- `risk_review`: 리스크 검토

각 모드는 기본 인격 세트를 따로 가집니다.

### requirements_default

대기업 기준의 전체 검토 세트입니다.

- Product Owner
- Business Analyst
- Program Manager
- Enterprise Architect
- Senior Engineer
- Platform Engineer
- Site Reliability Engineer
- QA Lead
- Security Reviewer
- Compliance Officer
- Data Governance Lead
- Accessibility Specialist
- UX Researcher

### brainstorm_default

아이디어 발산과 제품 방향 탐색에 집중하는 세트입니다.

- Product Owner
- Business Analyst
- Program Manager
- Enterprise Architect
- Senior Engineer
- UX Researcher

### risk_review_default

실패 가능성, 운영, 보안, 법무, 데이터 리스크에 집중하는 세트입니다.

- Security Reviewer
- Compliance Officer
- Data Governance Lead
- Platform Engineer
- Site Reliability Engineer
- QA Lead

## 모드 추가

새 모드를 추가하려면 `modes/my_mode.ini` 파일을 만듭니다.

```ini
[mode]
key = brainstorm
name = 브레인스토밍
description = 아이디어를 넓게 발산하고 가능성, 차별점, 사용자 가치 중심으로 후보를 만듭니다.
prompt = 아직 확정된 요구사항이 아니라 다양한 제품 아이디어, 기능 방향, 실험 후보를 폭넓게 제안하세요.
output_label = 아이디어 후보
```

## 인격 추가

인격은 `personas` 폴더의 `.ini` 파일로 관리합니다.

```ini
[persona]
name = Product Owner
role = 제품 책임자
focus = 사용자 가치, 범위, 우선순위
enabled = true
```

## 주요 명령

공통:

```text
?       현재 화면 도움말
Ctrl+C  프로그램 중단
```

모드 선택:

```text
번호  작업 모드 선택
s     선택한 모드로 다음 단계
?     도움말
```

인격 선택:

```text
번호  사용/미사용 전환
a     전체 사용
r     전체 미사용
s     저장 후 다음 단계
?     도움말
```

후보 검토:

```text
번호  채택/제외 전환
n     다음 항목
p     이전 항목
a     전체 채택
r     전체 제외
d     상세 보기
s     문서 저장
?     도움말
```

## AI 설정

AI 설정은 `.env` 파일에서 관리합니다. 현재 기본 설정은 로컬 vLLM 서버입니다.

```env
AI_PROVIDER=local
LOCAL_AI_BASE_URL=http://127.0.0.1:8000/v1
LOCAL_AI_API_KEY=vllm
LOCAL_AI_MODEL=Qwen/Qwen3-8B-AWQ
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4.1-mini
SERPAPI_API_KEY=
```

설정 선택:

```text
AI_PROVIDER=local   로컬 OpenAI 호환 서버 사용
AI_PROVIDER=openai  OpenAI API 사용
AI_PROVIDER=demo    API 없이 샘플 생성 로직 사용
```

로컬 AI 서버 확인 주소:

```text
http://127.0.0.1:8000/v1/models
```

## 저장되는 설정

선택한 작업 모드와 인격 목록은 `config.ini`에 저장됩니다.

```ini
[app]
active_mode = requirements
active_persona_set = requirements_default

[mode_persona_sets]
requirements = requirements_default
brainstorm = brainstorm_default
risk_review = risk_review_default
```

같은 인격 조합을 여러 모드에서 사용하면 새 세트를 계속 만들지 않고 기존 세트를 재사용합니다.
