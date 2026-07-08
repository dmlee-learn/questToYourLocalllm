# 03. 모듈별 상세 분석

## 3.1 [`models.py`](../requirements_tui/models.py:1) — 데이터 모델

### Enum
- [`Priority`](../requirements_tui/models.py:8) (`str, Enum`): `MUST="Must"`, `SHOULD="Should"`, `COULD="Could"`
  - ordering: MUST(0) < SHOULD(1) < COULD(2) → 값이 작을수록 우선
- [`Category`](../requirements_tui/models.py:14): `FUNCTIONAL`, `NON_FUNCTIONAL`, `UX`, `INTEGRATION`, `RISK`

### Dataclass (`slots=True`로 메모리 절약)
| 클래스 | 필드 | 용도 |
|---|---|---|
| [`SearchResult`](../requirements_tui/models.py:23) | title, url, snippet | 검색 결과 1건 |
| [`Persona`](../requirements_tui/models.py:30) | name, role, focus | AI 인격 |
| [`WorkMode`](../requirements_tui/models.py:37) | key, name, description, prompt, output_label | 상세 모드 |
| [`Requirement`](../requirements_tui/models.py:46) | id, title, description, category, priority, source_personas(list), rationale, accepted(bool=True) | 요구사항 후보 |
| [`ChatMessage`](../requirements_tui/models.py:58) | speaker, content | 대화 1발언 |

### 핵심 함수

#### [`normalize_title()`](../requirements_tui/models.py:63)
제목을 소문자+공백정규화 → 중복 판별 키로 사용.

#### [`merge_requirements()`](../requirements_tui/models.py:67)
여러 인격이 생성한 후보를 제목 기준 병합:
1. 정규화 키가 처음 보면 그대로 등록
2. 이미 있으면:
   - `source_personas` 합집합 (sorted, set)
   - 더 긴 `description` 채택
   - 빈 rationale 채우기
   - 더 높은 우선순위 유지 ([`_highest_priority()`](../requirements_tui/models.py:89))
3. 결과를 `REQ-001`부터 재번호 부여

## 3.2 [`config.py`](../requirements_tui/config.py:1) — 설정 관리

### AppSettings ([config.py:13](../requirements_tui/config.py:13))
```python
@dataclass(slots=True)
class AppSettings:
    root_dir: Path
    config_path: Path
    personas_dir: Path
    modes_dir: Path
    active_mode: str
    active_persona_set: str
    enabled_persona_names: list[str]
    mode_persona_sets: dict[str, str]
```

### 함수별 역할
| 함수 | 목적 |
|---|---|
| [`project_root()`](../requirements_tui/config.py:25) | `__file__` 기준 상위 1단계 = 프로젝트 루트 |
| [`load_env_file()`](../requirements_tui/config.py:29) | `.env` 수동 파싱 → `os.environ.setdefault` (python-dotenv 대용) |
| [`load_personas()`](../requirements_tui/config.py:42) | `personas/*.ini` 순회, `[persona]` 섹션, `enabled=true`만 로드 |
| [`load_modes()`](../requirements_tui/config.py:61) | `modes/*.ini` 순회, `[mode]` 섹션 → `WorkMode` 생성 |
| [`load_settings()`](../requirements_tui/config.py:81) | `config.ini` 읽어 활성 mode/set 매핑 + `AppSettings` 구성 |
| [`save_active_mode()`](../requirements_tui/config.py:107) | 모드 변경 시 `config.ini` 업데이트 + mode→set 연결 |
| [`get_persona_names_for_mode()`](../requirements_tui/config.py:122) | 모드에 매핑된 persona set 이름들 반환 |
| [`save_persona_set()`](../requirements_tui/config.py:131) | 인격 조합을 SHA1 기반 `set_xxxx` ID로 저장, 기존 동일 조합이면 재사용 |

### persona_set 저장 메커니즘
```
selected_names 정렬 → _find_existing_persona_set() 로 기존 탐색
    ├─ 있음 → 해당 set_id 재사용
    └─ 없음 → SHA1(정렬된 이름 10자리)로 set_xxxx 생성
config.ini에 [persona_set:set_id] 섹션 추가 + [mode_persona_sets] 매핑
```

## 3.3 [`agents.py`](../requirements_tui/agents.py:1) — AI 호출

### RequirementAgent 클래스
두 진입 메서드:
- [`generate()`](../requirements_tui/agents.py:37): batch 흐름 — 후보 5개 JSON 배열 요청
- [`chat()`](../requirements_tui/agents.py:12): chat 흐름 — 단일 발언 텍스트

### Provider 분기
```
os.getenv("AI_PROVIDER", "demo")
  ├─ "local"  → _chat_openai_compatible()
  ├─ "openai" → _chat_openai_compatible()
  └─ else     → 폴백 (demo)
```

### OpenAI 호환 호출 ([`_openai_compatible()`](../requirements_tui/agents.py:52))
- `local`: `LOCAL_AI_BASE_URL`(기본 `http://127.0.0.1:8000/v1`), `LOCAL_AI_API_KEY`, `LOCAL_AI_MODEL`
- `openai`: `https://api.openai.com/v1`, `OPENAI_API_KEY`, `OPENAI_MODEL`(기본 `gpt-4.1-mini`)
- 프롬프트는 persona/mode/topic/search context를 결합해 "5개의 JSON 후보" 요청
- temperature: brainstorm=0.4, 그 외=0.3

### Chat 호출 ([`_chat_openai_compatible()`](../requirements_tui/agents.py:137))
특징:
- 최근 12개 메시지를 compact하게 컨텍스트에 포함
- 시스템 프롬프트로 **한국어-only 강제 + 사고 태그 금지**
- `local` provider일 때 `chat_template_kwargs.enable_thinking=False` 추가 (Qwen3 사고 모델 대응)
- temperature 0.5

### 콘텐츠 정제
[`_clean_chat_content()`](../requirements_tui/agents.py:206):
1. `` 태그 제거 (정규식, DOTALL)
2. 접두 `` 블록 제거 (첫 빈줄 기준)
3. 따옴표 래핑 제거
4. 빈 결과 시 한국어 기본 메시지 반환

### JSON 파싱 ([`_load_json_rows()`](../requirements_tui/agents.py:216))
1. 백틱 코드펜스 제거, `json` 접두사 제거
2. `json.loads` 시도
3. 실패 시 `[` ~ `]` 범위 추출 후 재시도 (LLM이 여분 텍스트를 섞을 때 대응)
4. list 타입 강제

### 폴백 템플릿 ([`_mode_templates()`](../requirements_tui/agents.py:258))
모드별 3개 정적 후보:
- **brainstorm**: 아이디어 / 차별화 가능성 / 빠른 검증 실험
- **risk_review**: 리스크 / 완화 방안 / 승인 필요 지점
- **기본(requirements)**: 관점 요구사항 / 검토 가능한 설명 / 문서화 기준

`rationale`에는 모드명·인격 역할·첫 검색결과 제목을 포함해 출처 표시.

## 3.4 [`search.py`](../requirements_tui/search.py:1) — 검색

### SearchClient.search()
```
SERPAPI_API_KEY 있음 → _serpapi() (실제 Google 결과)
키 없음             → _fallback() (오프라인 5개 템플릿)
```

### SerpAPI ([`_serpapi()`](../requirements_tui/search.py:18))
- 엔진 `google`, 쿼리 `{topic} software requirements best practices`
- `organic_results`에서 title/link/snippet 추출

### 폴백 ([`_fallback()`](../requirements_tui/search.py:42))
요구사항 작성 모범사례 5개:
1. 목표·사용자 문제 먼저 정의
2. 기능/비기능 요구사항 분리
3. 사용자 승인 흐름 포함
4. 출처·근거 기록
5. 작은 단위 ID 부여

URL은 `offline://best-practice/N` 형식.

## 3.5 [`document.py`](../requirements_tui/document.py:1) — 문서 생성

### write_requirements_document()
출력: `docs/requirements-YYYYMMDD-HHMMSS.md`

문서 구조:
```markdown
# {topic} {mode.name} 문서
- 작성일 / 작업 모드 / 모드 설명 / 채택 항목 수

## 1. 목적
## 2. 검색 및 참고 컨텍스트        ← search_results (batch만)
## 3. 최종 {output_label}           ← accepted 항목 상세
### REQ-001. {title}
- 구분 / 우선순위 / 제안 인격 / 설명 / 근거
## 4. 제외된 항목                   ← rejected 항목 목록
```

`accepted`만 본문 상세 기술, `rejected`는 목록만.

## 3.6 [`ui.py`](../requirements_tui/ui.py:1) — TUI 렌더링

### Style / color
- [`Style`](../requirements_tui/ui.py:10): ANSI escape 상수 모음 (RESET/DIM/BOLD/컬러/BORDER)
- [`color()`](../requirements_tui/ui.py:26): `{code}{text}{RESET}` 래핑
- [`ANSI_RE`](../requirements_tui/ui.py:23): ANSI 시퀀스 제거 정규식 (너비 계산용)

### 동아시아 폭 보정
한글/한자(전각)를 2칸으로 계산해 정렬 깨짐 방지:
- [`visible_width()`](../requirements_tui/ui.py:38): `unicodedata.east_asian_width`가 `F`/`W`면 2, 아니면 1
- [`crop_plain()`](../requirements_tui/ui.py:46): 지정 폭에서 자르기
- [`fit()`](../requirements_tui/ui.py:59): 폭 맞춤 + `…` 생략표시 + 패딩
- [`wrap()`](../requirements_tui/ui.py:65): `textwrap.wrap` 래퍼

### 패널 시스템
- [`panel()`](../requirements_tui/ui.py:69): `+---+` 테두리 박스, 헤더 + 본문 라인, height로 패딩/자르기
- [`join_columns()`](../requirements_tui/ui.py:89): 좌/우 패널을 같은 높이로 이어붙임
- [`status_text()`](../requirements_tui/ui.py:101): OK(초록) / RUN(노랑) / WAIT(파랑) / SKIP(흐림) / ERR(빨강)

### 대시보드 ([`render_dashboard()`](../requirements_tui/ui.py:116))
6개 패널 그리드:
```
┌─ Pipeline ──────────┬─ {side_title} ─┐
│ (9단계 상태)        │ (선택 정보)    │
├─ {main_title} ──────┼─ Files ────────┤
│ (메인 콘텐츠)       │ (최근 문서)    │
├─ Events ───────────┼─ Command Msg ─┤
│ (최근 3 이벤트)     │ (입력 안내)    │
└─────────────────────┴────────────────┘
```
- 폭 = `min(terminal_width(), 132)`, 우측 폭 30 고정
- 매 호출마다 `clear_screen()` 후 전체 재렌더링

### file_lines ([ui.py:154](../requirements_tui/ui.py:154))
cwd 기준 `docs/` (최근 3개) + `logs/` (최근 2개) `.md` 파일 목록.
