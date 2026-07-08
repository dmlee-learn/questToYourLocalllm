# 04. 설정 구조 (ini 기반)

이 프로젝트는 모든 설정을 **INI 파일**로 관리합니다. 코드 변경 없이 파일 추가/수정만으로 인격·모드를 확장할 수 있는 선언적 구조입니다.

## 4.1 설정 파일 계층

```
.env                # 비밀키/엔드포인트 (환경 변수)
config.ini          # 런타임 상태 (활성 모드·인격 세트)
personas/*.ini      # 인격 정의 (정적)
modes/*.ini         # 모드 정의 (정적)
```

## 4.2 `.env` — AI / 검색 설정

수동 파싱되어 `os.environ.setdefault`로 주입됩니다 ([`load_env_file()`](../requirements_tui/config.py:29)).

```env
# AI Provider 선택: local | openai | (미설정=demo 폴백)
AI_PROVIDER=local

# local (vLLM OpenAI 호환 서버)
LOCAL_AI_BASE_URL=http://127.0.0.1:8000/v1
LOCAL_AI_API_KEY=vllm
LOCAL_AI_MODEL=Qwen/Qwen3-8B-AWQ

# openai
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4.1-mini

# 검색 (SerpAPI, 비어있으면 오프라인 폴백)
SERPAPI_API_KEY=
```

- `#`로 시작하는 줄과 빈 줄은 무시
- `KEY=VALUE` 형식, 따옴표 자동 제거
- `setdefault` 사용 → 이미 환경 변수가 있으면 덮어쓰지 않음

## 4.3 `config.ini` — 런타임 상태

앱 실행 중 변경되는 상태를 저장합니다.

### `[app]` 섹션
```ini
[app]
active_mode = brainstorm              # 현재 선택된 상세 모드 키
active_persona_set = brainstorm_default  # 현재 활성 인격 세트 ID
```

### `[mode_persona_sets]` 섹션
모드 ↔ 인격 세트 매핑:
```ini
[mode_persona_sets]
requirements = requirements_default
brainstorm = brainstorm_default
risk_review = risk_review_default
free_chat = set_1672166d6f
```
모드 선택 시 이 매핑을 참조해 해당 모드의 기본 인격 조합을 불러옵니다.

### `[persona_set:ID]` 섹션
인격 조합 단위. 사용자가 인격을 변경하면 새 세션 생성 또는 기존 재사용:
```ini
[persona_set:brainstorm_default]
name = brainstorm_default
enabled_personas = Business Analyst,Enterprise Architect,Product Owner,Program Manager,Senior Engineer,UX Researcher
updated_at = 2026-07-07 06:30:00
```

### 세션 ID 생성 규칙
[`save_persona_set()`](../requirements_tui/config.py:131):
1. 선택된 인격 이름 정렬
2. [`_find_existing_persona_set()`](../requirements_tui/config.py:182)로 동일 조합 탐색
3. 있으면 해당 ID 재사용 (중복 누적 방지)
4. 없으면 `SHA1(정렬된이름 joined by \n)[:10]` → `set_xxxxxx`

이렇게 하면 같은 인격 조합을 여러 번 저장해도 config.ini가 무한 증식하지 않습니다.

## 4.4 `personas/*.ini` — 인격 정의

13개 전문가 인격이 정의되어 있습니다.

### 포맷
```ini
[persona]
name = Product Owner
role = 제품 책임자
focus = 사용자 가치, 범위, 우선순위
enabled = true
```

| 필드 | 필수 | 설명 |
|---|---|---|
| `name` | 선택 (기본=파일명) | 표시 이름 |
| `role` | 선택 | 역할 표시 |
| `focus` | 선택 | 관점 키워드 (AI 프롬프트에 사용) |
| `enabled` | 선택 (기본 true) | false면 로드에서 제외 |

### 현재 정의된 인격 목록
| 파일 | name | role | focus |
|---|---|---|---|
| accessibility_specialist | Accessibility Specialist | 접근성 전문가 | WCAG, 스크린리더, 키보드 접근성 |
| business_analyst | Business Analyst | 비즈니스 분석가 | 비즈니스 가치, 프로세스, KPI |
| compliance_officer | Compliance Officer | 규정 준수 담당 | 법规·정책·감사 |
| data_governance_lead | Data Governance Lead | 데이터 거버넌스 | 데이터 품질·보존·분류 |
| enterprise_architect | Enterprise Architect | 엔터프라이즈 아키텍트 | 아키텍처·통합·표준 |
| platform_engineer | Platform Engineer | 플랫폼 엔지니어 | 인프라·CI/CD·운영 |
| product_owner | Product Owner | 제품 책임자 | 사용자 가치·범위·우선순위 |
| program_manager | Program Manager | 프로그램 매니저 | 일정·의존성·리스크 |
| qa_lead | QA Lead | QA 리드 | 테스트 품질·검증 |
| security_reviewer | Security Reviewer | 보안 검토자 | 위협 모델·취약점 |
| senior_engineer | Senior Engineer | 시니어 엔지니어 | 구현 가능성·기술 부채 |
| site_reliability_engineer | Site Reliability Engineer | SRE | 가용성·관측성·운영 |
| ux_researcher | UX Researcher | UX 리서처 | 사용자 조사·편의성 |

## 4.5 `modes/*.ini` — 모드 정의

### 포맷
```ini
[mode]
key = requirements
name = 요구사항 정리
description = 구현 가능한 프로그램 요구사항 후보를 만들고...
prompt = 기능 요구사항, 비기능 요구사항, UX, 통합, 리스크를...
output_label = 요구사항 후보
```

| 필드 | 필수 | 설명 |
|---|---|---|
| `key` | 선택 (기본=파일명) | 내부 식별자, 흐름 분기에 사용 |
| `name` | 선택 | 표시 이름 |
| `description` | 선택 | 화면·문서에 표시되는 설명 |
| `prompt` | 선택 (기본=description) | AI 호출 시 mode 지시문 |
| `output_label` | 선택 (기본 "후보") | 문서·화면의 후보 라벨 |

### 정의된 모드
| key | name | 흐름 제약 |
|---|---|---|
| `requirements` | 요구사항 정리 | batch + chat |
| `brainstorm` | 아이디어/브레인스토밍 | batch + chat |
| `risk_review` | 리스크 검토 | batch + chat |
| `free_chat` | 자유 대화 | **chat 전용** ([`select_mode()`](../requirements_tui/app.py:123)에서 batch일 때 제외) |

## 4.6 인격 세트 동작 예시

### 기본 제공 세트
[`config.ini`](../config.ini:1)에 미리 정의된 모드별 기본 조합:
- `requirements_default` / `enterprise`: 13개 전원
- `brainstorm_default`: 6개 (BA/EA/PO/PM/SE/UX)
- `risk_review_default`: 6개 (Compliance/DG/PE/QA/Sec/SRE)
- `free_chat_default`: 3개 (PO/SE/UX)

### 사용자 세트 예시 (이미 생성됨)
```
set_db2764fde8: Accessibility Specialist, Business Analyst, Product Owner
set_1672166d6f: Business Analyst, Product Owner  ← free_chat에 매핑됨
```

### 동작 흐름
```
사용자가 인격 토글 → s 입력
  └─ save_persona_set()
       ├─ 정렬된 이름 키로 기존 세트 탐색
       │   ├─ 발견 → set_id 재사용
       │   └─ 미발견 → set_<sha1[:10]> 새 섹션 추가
       ├─ [mode_persona_sets]에 mode.key → set_id 매핑 갱신
       └─ [app] active_persona_set 갱신
```

이후 같은 모드를 다시 선택하면 저장된 세트가 자동 로드됩니다.

## 4.7 확장 가이드

### 새 인격 추가
1. `personas/`에 `my_persona.ini` 생성
2. `[persona]` 섹션 작성, `enabled = true`
3. 앱 재실행 → 자동으로 선택 목록에 표시

### 새 모드 추가
1. `modes/`에 `my_mode.ini` 생성
2. `[mode]` 섹션 작성 (key/name/description/prompt/output_label)
3. `config.ini`의 `[mode_persona_sets]`에 기본 세트 매핑 추가 (선택)
4. 앱 재실행 → 모드 선택 화면에 표시

코드 수정은 불필요합니다.
