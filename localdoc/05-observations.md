# 05. 설계 특징 및 개선 포인트

## 5.1 설계 강점

### ① 외부 의존성 제로 (Zero Dependency)
- 표준 라이브러리만 사용 → `pip install` 없이 즉시 실행 가능
- 배포/실행 환경 제약이 적고 컨테이너화 부담 최소
- `urllib.request`로 HTTP, `configparser`로 설정, `unicodedata`로 한글 폭 처리

### ② 오프라인 친화적 폴백
모든 외부 호출이 대체 경로를 가집니다:
| 모듈 | 정상 경로 | 폴백 |
|---|---|---|
| [`agents.generate()`](../requirements_tui/agents.py:37) | OpenAI/Local API | [`_mode_templates()`](../requirements_tui/agents.py:258) 모드별 정적 후보 |
| [`agents.chat()`](../requirements_tui/agents.py:12) | OpenAI/Local API | 한국어 기본 발언 |
| [`search.search()`](../requirements_tui/search.py:12) | SerpAPI | 5개 베스트프랙티스 템플릿 |

`AI_PROVIDER=demo` 또는 API 키 미설정 상태에서도 완전한 워크플로를演示할 수 있습니다.

### ③ OpenAI 호환 Abstraction
- `local` (vLLM) / `openai` 두 provider를 동일 인터페이스로 처리
- Qwen3 사고 모델 대응: `chat_template_kwargs.enable_thinking=False` + 한국어-only 시스템 프롬프트로 `` 태그·영어 출력 억제
- [`_load_json_rows()`](../requirements_tui/agents.py:216)의 너그러운 JSON 파서는 LLM이 코드펜스/여분 텍스트를 섞어도 복구
- [`_clean_chat_content()`](../requirements_tui/agents.py:206)가 `` 래핑·따옴표 등 잔여물 제거

### ③-1 언어 강제와 자동 감지
- `.env`의 `AI_LANGUAGE_FORCE`로 출력 언어를 강제 가능
- `auto`일 때는 주제, 모드, 사용자 입력, 최근 대화 문장을 보고 자동 감지
- `ko`, `en`, `ja`, `zh` 같은 코드와 `Korean`, `English` 같은 언어명을 모두 허용
- 설치 없이 설정값만 바꿔서 다국어 응답을 시험할 수 있음

### ④ 상태 영속화와 중복 방지
[`save_persona_set()`](../requirements_tui/config.py:131)의 설계:
- SHA1 기반 세션 ID → 같은 인격 조합은 재사용 (config.ini 무한 증식 방지)
- 모드 ↔ 세트 매핑 → 모드 선택 시 마지막 인격 조합 자동 복원
- 모든 변경이 `config.ini`에 즉시 반영

### ⑤ 동아시아 폭 보정 TUI
[`ui.py`](../requirements_tui/ui.py:1)의 `visible_width()`/`fit()`/`crop_plain()`이 `unicodedata.east_asian_width`로 한글/한자를 2칸 계산 → 터미널 정렬 깨짐 방지. 네이티브 textwrap은 이를 처리하지 못해 별도 구현이 필요했습니다.

### ⑥ 선언적 확장성
인격/모드를 ini 파일 추가만으로 확장:
- 새 인격 → `personas/*.ini` 추가 (코드 수정 없음)
- 새 모드 → `modes/*.ini` 추가 (코드 수정 없음)
- 관성 폴더 glob → 자동 로드

### ⑦ 관찰 가능한 실행 흐름
- `events` 리스트가 모든 주요 동작을 타임스탬프와 함께 기록 → Events 패널에 표시
- Pipeline 상태(OK/RUN/WAIT)로 진행 단계 가시화
- 사이드 Files 패널이 생성된 `docs/`·`logs/` 파일을 실시간 표시

## 5.2 개선 포인트

### ① 예외 무음 삼킴
**현재**:
- [`agents.chat()`](../requirements_tui/agents.py:27): `except Exception: pass` → AI 예외가 조용히 무시되고 기본 폴백 발언만 나옴
- [`agents.generate()`](../requirements_tui/agents.py:48): 예외 발생 시 폴백으로 전환되지만 로그 없음

**영향**: API 실패 원인(네트워크/키 오류/모델 응답 이상)을 사용자/개발자가 알 수 없음.

**개선 제안**:
- `events`에 `error` 타입 추가 및 Events 패널에 ERR 색상 표시 ([`status_text()`](../requirements_tui/ui.py:101)에 이미 ERR 정의됨)
- `logging` 모듈 도입 또는 예외 타입별 차등 처리 (인증 오류 vs 일시적 네트워크 오류)

### ② 전체 재렌더링 방식
**현재**: [`render_dashboard()`](../requirements_tui/ui.py:116)가 매번 `clear_screen()` + 전체 출력.

**영향**: 큰 화면·빠른 입력 시 flicker, 불필요한 CPU 사용.

**개선 제안**:
- 출력 버퍼 diff 렌더링 (이전 프레임과 비교해 변경 라인만 갱신)
- `curses` 전환 또는 `rich`/`textual` 도입 검토 (단, 현 설계의 "의존성 0" 강점과 trade-off)
- 현재 방식은 단순성·호환성이 뛰어나므로 반드시 교체할 필요는 없음

### ③ cwd 기반 상대 경로
**현재**: [`file_lines()`](../requirements_tui/ui.py:157)가 `os.path.isdir("docs")` 등 cwd 기준.

**영향**: 다른 디렉토리에서 실행하면 Files 패널이 빈 목록 표시.

**개선 제안**: `settings.root_dir` 기준 절대 경로 사용:
```python
root = settings.root_dir
docs_dir = root / "docs"
```
이를 위해 `render_dashboard()`에 root_dir 전달 또는 모듈 레벨 상태 필요.

### ④ 하드코딩된 매직 넘버
[`ui.py`](../requirements_tui/ui.py:1) 전역:
- `right_width = 30`, `left_width = width - 31` ([render_dashboard](../requirements_tui/ui.py:131))
- `main_height`, `bottom_height` 호출마다 상수 전달
- `events[-3:]`, `personas[:7]`, `personas[:12]` 등 슬라이스 한계

**개선 제안**: 설정 데이터클래스(`LayoutConfig`)로 중앙화, 터미널 폭에 비례해 동적 계산.

### ⑤ extract_chat_candidates 휴리스틱
**현재** ([`extract_chat_candidates()`](../requirements_tui/app.py:316)):
- 제목 = `content.split(".")[0][:36]` (첫 문장 36자)
- 최근 12개 비-User 메시지만

**영향**: AI 발언이 긴 문장이거나 첫 문장이 제목으로 부적절하면 후보 품질 저하.

**개선 제안**:
- AI에게 별도 "한 줄 요약"을 요청하는 2단 호출
- 정규식/키워드로 핵심 명사 추출 (예: 첫 명사구)
- 사용자가 추출 시 제목 후보를 편집하는 단계 추가

### ⑥ Chat 히스토리 압축
**현재** ([`_chat_openai_compatible()`](../requirements_tui/agents.py:155)): 최근 12개 메시지를 단순 join.

**영향**: 긴 대화에서 컨텍스트 누락, 토큰 한계 초과 시 429/실패.

**개선 제안**:
- 토큰 추정 → 한계 초과 시 오래된 메시지 요약 압축
- 시스템 프롬프트에 "지금까지 합의된 요점" 섹션을 별도 관리

### ⑦ 동시/순차 발언
**현재** [`chat_room()`](../requirements_tui/app.py:388): 인격이 순차 동기 호출.

**영향**: 인격 N개 → 응담 N배 대기.

**개선 제안** (batch 흐름 [`generate_candidates()`](../requirements_tui/app.py:252)도 동일):
- `concurrent.futures.ThreadPoolExecutor`로 병렬화
- 단, 진행 표시 업데이트 타이밍 조정 필요

### ⑧ 테스트 부재
- `tests/` 디렉토리 없음
- 특히 [`merge_requirements()`](../requirements_tui/models.py:67), [`_load_json_rows()`](../requirements_tui/agents.py:216), [`_clean_chat_content()`](../requirements_tui/agents.py:206)는 순수 함수라 단위 테스트 적합
- [`extract_chat_candidates()`](../requirements_tui/app.py:316)의 휴리스틱도 회귀 테스트 가치 있음

## 5.3 총평

**포지션**: 가볍고 자급자족적인 멀티 인격 요구사항 워크샵 도구.

**강력한 점**:
- 설치 없이 어디서나 실행 (표준 라이브러리 + 폴백)
- 오프라인演示부터 로컬 LLM, 클라우드 API까지 단일 코드베이스 커버
- ini 기반 선언적 확장 (인격/모드 추가가 코드 수정 없음)
- 한국어 TUI 정렬까지 신경 쓴 디테일

**trade-off**:
- 단순성/호환성 우선 → diff 렌더링·비동기·고급 TUI 미도입
- 예외 무음 → 견고함은 있으나 관측성 부족
- 휴리스틱 추출 → 빠르지만 품질 변동

프로토타입/내부 도구/교육용으로 훌륭한 출발점이며, 프로덕션 확장 시 위 개선 포인트를 점진적 도입하면 됩니다.
