# AI Requirements TUI

여러 AI 인격과 검색 결과를 이용해 프로그램 개발용 요구사항 후보를 만들고, 사용자가 최종 반영 여부를 고른 뒤 Markdown 요구사항 문서를 작성하는 Python TUI 샘플입니다.

화면은 터미널 안에서 `Pipeline`, 대화/후보 목록, 참여자/파일 정보, 이벤트, `Command Message` 입력 영역으로 나뉩니다. 어느 화면에서든 `?` 또는 `/`를 입력하면 현재 상태에 맞는 도움말을 볼 수 있습니다.

## 실행

```powershell
cd C:\Users\siwon\Documents\Codex\2026-07-07\new-chat\outputs\requirements_ai_tui
python -m requirements_tui
```

## 기본 사용 흐름

시작하면 먼저 큰 진행 방식을 고릅니다.

```text
1 현재 방식
  검색 컨텍스트와 여러 인격의 답변을 한 번에 생성한 뒤 후보를 검토합니다.

2 이어지는 대화
  AI 인격들과 대화방에서 계속 이야기하다가 필요한 시점에 후보를 추출합니다.
```

그 다음 상세 모드를 고릅니다.

```text
requirements  요구사항 정리
brainstorm    아이디어/브레인스토밍
risk_review   리스크 검토
free_chat     자유 대화
```

`free_chat`은 이어지는 대화 방식에서 사용할 수 있으며, 오른쪽 패널에 참여자 정보가 표시됩니다.

## 이어지는 대화 명령

대화방의 `Message >` 입력창에서 `/`를 입력하면 명령 힌트가 표시됩니다.

```text
/             명령 힌트 표시
/round        모든 참여자가 한 번씩 발언
/ask N 메시지 N번 참여자에게만 질문
/extract      대화 내용에서 후보를 추출하고 검토 화면으로 이동
/review       /extract와 동일하게 검토 화면으로 이동
/save         현재 대화 로그 저장
/quit         문서 작성 없이 종료
```

일반 문장을 입력하면 사용자 메시지로 기록되고 선택된 모든 인격이 차례로 답변합니다. 대화 로그는 자동으로 `logs/chat-YYYYMMDD-HHMMSS.md` 형식으로 저장됩니다.

## 현재 방식 명령

현재 방식은 다음 순서로 진행됩니다.

```text
1. 상세 모드 선택
2. 참여 인격 선택
3. 주제 입력
4. 검색 컨텍스트 확인
5. 인격별 후보 생성
6. 후보 채택/제외 검토
7. Markdown 문서 저장
```

검토 화면의 주요 명령은 다음과 같습니다.

```text
번호  후보 채택/제외 전환
n     다음 후보
p     이전 후보
a     전체 채택
r     전체 제외
d     상세 보기
s     문서 저장
?     현재 화면 도움말
```

문서는 `docs/requirements-YYYYMMDD-HHMMSS.md`에 저장됩니다.

## AI 설정

AI 설정은 `.env` 파일에서 관리합니다. 기본 예시는 로컬 vLLM OpenAI 호환 서버입니다.

```env
AI_PROVIDER=local
AI_LANGUAGE_FORCE=auto
LOCAL_AI_BASE_URL=http://127.0.0.1:8000/v1
LOCAL_AI_API_KEY=vllm
LOCAL_AI_MODEL=Qwen/Qwen3-8B-AWQ
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4.1-mini
SERPAPI_API_KEY=
```

언어 강제 설정:

```env
AI_LANGUAGE_FORCE=auto
```

지원 값은 `auto`, `ko`, `en`, `ja`, `zh`이며, `Korean`, `English`처럼 언어명을 직접 써도 됩니다. `auto`일 때는 주제와 입력 문장을 보고 자동 감지합니다.

지원하는 provider:

```text
AI_PROVIDER=local   로컬 OpenAI 호환 서버 사용
AI_PROVIDER=openai  OpenAI API 사용
AI_PROVIDER=demo    API 없이 샘플 응답 사용
```

로컬 서버 모델 확인 주소:

```text
http://127.0.0.1:8000/v1/models
```

## 인격과 모드

인격은 `personas/*.ini`, 상세 모드는 `modes/*.ini` 파일에서 읽습니다.

인격 예시:

```ini
[persona]
name = Product Owner
role = 제품 책임자
focus = 사용자 가치, 범위, 우선순위
enabled = true
```

모드 예시:

```ini
[mode]
key = brainstorm
name = 브레인스토밍
description = 다양한 제품 아이디어와 실험 방향을 발산합니다.
prompt = 아직 확정 요구사항으로 좁히지 말고 가능한 선택지를 제안하세요.
output_label = 아이디어 후보
```

## 기본 인격 세트

모드별 기본 인격 세트가 `config.ini`에 저장되어 다음 실행 때도 유지됩니다. 같은 인격 조합이면 새 세트를 계속 만들지 않고 기존 세트를 재사용합니다.

```ini
[mode_persona_sets]
requirements = requirements_default
brainstorm = brainstorm_default
risk_review = risk_review_default
free_chat = free_chat_default
```

기본 세트 요약:

```text
requirements_default
  Product Owner, Business Analyst, Program Manager, Enterprise Architect,
  Senior Engineer, Platform Engineer, Site Reliability Engineer, QA Lead,
  Security Reviewer, Compliance Officer, Data Governance Lead,
  Accessibility Specialist, UX Researcher

brainstorm_default
  Product Owner, Business Analyst, Program Manager, Enterprise Architect,
  Senior Engineer, UX Researcher

risk_review_default
  Security Reviewer, Compliance Officer, Data Governance Lead,
  Platform Engineer, Site Reliability Engineer, QA Lead

free_chat_default
  Product Owner, Senior Engineer, UX Researcher
```

## 샘플 주제

```text
사내 문서 검색 결과를 요약해 주는 AI 업무 지원 도구
```

추천 흐름:

```text
2 이어지는 대화
free_chat 또는 brainstorm 선택
주제 입력
/round
아이디어 두 개만 더 내주세요
/extract
검토 화면에서 채택할 후보 선택
s
```
