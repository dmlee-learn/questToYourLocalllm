# 02. 아키텍처 및 데이터 흐름

## 2.1 모듈 의존 관계

```
                 __main__.py
                      │
                      ▼
                   app.py ◄──── 메인 컨트롤러 (화면/흐름)
                  /  |  \  \
                 /   |   \  \
                ▼    ▼    ▼  ▼
          config  agents  search  document
              │     │       │        │
              └─────┴───────┴────────┘
                      ▲
                      │
                   models.py  (공통 데이터 모델)
                      ▲
                      │
                    ui.py  (TUI 렌더링)
```

- `models.py`는 다른 모듈 전체의 기반이 되는 데이터 구조 정의
- `ui.py`는 `app.py`만 사용 (다른 비즈니스 로직은 ui에 의존하지 않음)
- `agents.py`, `search.py`, `document.py`는 모두 `models.py`의 타입만 사용 → 느슨한 결합

## 2.2 Pipeline 단계

[`base_pipeline()`](../requirements_tui/app.py:38)가 9단계 상태를 생성:

| 순서 | 단계 | 의미 | 상태 |
|---|---|---|---|
| 1 | flow | 진행 방식 선택 | WAIT |
| 2 | mode | 상세 모드 선택 | WAIT |
| 3 | persona | 참여 인격 선택 | WAIT |
| 4 | topic | 주제 입력 | WAIT |
| 5 | search | 검색 컨텍스트 (batch만) | WAIT |
| 5 | chat | 이어지는 대화 (chat만) | WAIT |
| 6 | generate | 후보 생성 | WAIT |
| 7 | review | 채택/제외 | WAIT |
| 8 | document | 문서 저장 | WAIT |

현재 단계 이전은 `OK`, 현재는 `RUN`, 이후는 `WAIT`로 표시.

## 2.3 전체 동작 흐름

```
main() [app.py:455]
 │
 ├─ configure_console()        # UTF-8 인코딩 설정
 ├─ load_settings()             # config.ini → AppSettings
 ├─ load_env_file()             # .env → os.environ
 ├─ load_modes()                # modes/*.ini → list[WorkMode]
 ├─ load_personas()             # personas/*.ini → list[Persona]
 │
 ├─ select_flow()               # batch | chat
 ├─ select_mode()               # WorkMode 선택 + config.ini 저장
 ├─ select_personas()           # 인격 토글 + persona_set 저장
 ├─ collect_topic()             # 주제 입력
 │
 ├─ if flow == chat:
 │    └─ chat_room()
 │         ├─ /round, /ask, /save, /quit 대화 명령
 │         ├─ 매 발언마다 write_chat_log() 자동 저장
 │         └─ /extract|/review → extract_chat_candidates()
 │              (chat 흐름은 후보를 반환하고 → review로)
 │
 ├─ else (batch):
 │    ├─ show_search_results()  # SearchClient.search()
 │    └─ generate_candidates()  # 각 인격별 AI 호출 + merge_requirements()
 │
 ├─ review_requirements()       # 토글/전체/상세/저장
 │
 └─ write_requirements_document() # docs/requirements-*.md
      (chat 흐름에서 후보가 없으면 /quit → 종료)
```

## 2.4 Batch 워크플로 상세

```
1. 상세 모드 선택      → select_mode()
2. 참여 인격 선택      → select_personas()
3. 주제 입력           → collect_topic()
4. 검색 컨텍스트 확인 → show_search_results()
     └─ SearchClient.search()
          ├─ SerpAPI (키 있음) → 실제 Google 결과
          └─ fallback (키 없음) → 오프라인 베스트프랙티스 5개
5. 인격별 후보 생성    → generate_candidates()
     └─ for persona in personas:
          agent.generate(topic, persona, search_results, mode)
            ├─ openai/local → JSON 5개 후보
            └─ fallback → 모드별 템플릿 3개
     └─ merge_requirements() → 제목 정규화로 중복 병합, REQ-001 재번호
6. 후보 채택/제외 검토 → review_requirements()
7. Markdown 문서 저장  → write_requirements_document()
```

## 2.5 Chat 워크플로 상세

```
chat_room() [app.py:334]
 메시지 입력 루프 (Message >)
   │
   ├─ /               → command_hints() 표시
   ├─ /quit           → 로그 저장 후 빈 리스트 반환 → 종료
   ├─ /save           → write_chat_log() 저장
   ├─ /extract|/review → 로그 저장 + extract_chat_candidates()
   │                     → 후보 리스트 반환 → review로
   ├─ /round          → "다음 아이디어 제안" 프롬프트 → 전원 발언
   ├─ /ask N 메시지   → N번 인격만 발언
   └─ 일반 문장       → 사용자 메시지 기록 → 전원 발언
        │
        └─ for persona in speakers:
             agent.chat(topic, persona, mode, messages, prompt)
             발언마다 write_chat_log() 자동 저장 (append)
```

후보 추출 로직 ([`extract_chat_candidates()`](../requirements_tui/app.py:316)):
- 최근 비-User 메시지 최대 12개에서 추출
- 제목 = 첫 문장 36자 이내
- 모드에 따라 category/priority 자동 분류
  - `risk_review` → Category.RISK
  - `brainstap`/`free_chat` → Priority.COULD
  - 그 외 → Priority.SHOULD

## 2.6 데이터 생명주기

```
[in-memory]
  Persona  ──────────────► Requirement.source_personas
  WorkMode ─────┐
                ├─► Requirement (id,title,desc,category,priority,...)
  SearchResult─┘        ▲
                         │ generate() / extract_chat_candidates()
                         │
[persisted]              │
  .env ─────────► os.environ ─► agents.py / search.py
  config.ini ───► AppSettings ◄──── save_active_mode() / save_persona_set()
  personas/*.ini ► Persona 리스트
  modes/*.ini ──► WorkMode 리스트
                                  docs/requirements-*.md ◄── write_requirements_document()
                                  logs/chat-*.md ◄────────── write_chat_log()
```

## 2.7 에러/인터럽트 처리

- [`main()`](../requirements_tui/app.py:455)의 `try/except KeyboardInterrupt` → `130` 반환 (POSIX 관례)
- [`agents.generate()`](../requirements_tui/agents.py:37): API 예외 시 자동 폴백
- [`agents.chat()`](../requirements_tui/agents.py:12): API 예외 시 무음 폴백 (`except Exception: pass`)
- [`search.search()`](../requirements_tui/search.py:12): 키 없으면 바로 fallback (예외 아님)
