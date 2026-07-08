from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

from .agents import RequirementAgent
from .config import (
    AppSettings,
    get_persona_names_for_mode,
    load_env_file,
    load_modes,
    load_personas,
    load_settings,
    save_active_mode,
    save_persona_set,
)
from .document import write_requirements_document
from .models import Category, ChatMessage, Persona, Priority, Requirement, WorkMode, merge_requirements
from .search import SearchClient
from .ui import Style, color, render_dashboard, wrap


FLOW_BATCH = "batch"
FLOW_CHAT = "chat"


def configure_console() -> None:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def now() -> str:
    return datetime.now().strftime("%H:%M:%S")


def base_pipeline(stage: str) -> list[tuple[str, str, str]]:
    rows = [
        ("flow", "WAIT", "진행 방식 선택"),
        ("mode", "WAIT", "상세 모드 선택"),
        ("persona", "WAIT", "참여 인격 선택"),
        ("topic", "WAIT", "주제 입력"),
        ("search", "WAIT", "검색 컨텍스트"),
        ("chat", "WAIT", "이어지는 대화"),
        ("generate", "WAIT", "후보 생성"),
        ("review", "WAIT", "채택/제외"),
        ("document", "WAIT", "문서 저장"),
    ]
    order = [name for name, _, _ in rows]
    active_index = order.index(stage) if stage in order else -1
    output = []
    for index, (name, status, detail) in enumerate(rows):
        if index < active_index:
            status = "OK"
        elif index == active_index:
            status = "RUN"
        output.append((name, status, detail))
    return output


def pause(message: str = "계속하려면 Enter를 누르세요.") -> None:
    input(f"\n{message}")


def show_help(stage: str, events: list[str], personas: list[Persona] | None = None) -> None:
    help_map = {
        "flow": ["1 현재 방식: 후보를 한 번에 생성하고 검토합니다.", "2 이어지는 대화: AI 인격들과 대화하며 후보를 뽑습니다.", "s 선택 확정"],
        "mode": ["번호 상세 모드 선택", "s 선택한 상세 모드로 진행", "상세 모드는 modes 폴더의 ini 파일에서 읽습니다."],
        "persona": ["번호 사용/미사용 전환", "a 전체 사용", "r 전체 미사용", "s 저장 후 진행"],
        "topic": ["주제를 입력하고 Enter를 누릅니다.", "예: 사내 문서 검색과 요약을 도와주는 AI 업무 지원 도구"],
        "chat": ["/ 명령어 힌트", "/round 참여자 전체 1회 발언", "/ask 번호 메시지: 특정 인격에게 질문", "/extract 대화에서 후보 추출", "/review 추출 후 검토", "/save 로그 저장", "/quit 종료"],
        "review": ["번호 채택/제외", "n 다음", "p 이전", "a 전체 채택", "r 전체 제외", "d 상세", "s 저장"],
    }
    render_dashboard(
        title="AI Requirements Workshop",
        pipeline=base_pipeline(stage),
        main_title=f"Help: {stage}",
        main_lines=help_map.get(stage, []) + ["", "? 현재 화면 도움말", "Ctrl+C 중단"],
        side_title="Participants",
        side_lines=[p.name for p in (personas or [])[:7]],
        events=events,
        message="Enter를 누르면 돌아갑니다.",
        main_height=16,
        bottom_height=6,
    )
    pause()


def select_flow(events: list[str]) -> str:
    selected = FLOW_BATCH
    while True:
        lines = [
            f"{'>' if selected == FLOW_BATCH else ' '} 1 현재 방식",
            "    검색 컨텍스트와 인격별 후보를 한 번에 생성한 뒤 검토합니다.",
            f"{'>' if selected == FLOW_CHAT else ' '} 2 이어지는 대화",
            "    참여 인격들과 대화하면서 아이디어를 발전시키고 후보를 추출합니다.",
        ]
        render_dashboard(
            title="AI Requirements Workshop",
            pipeline=base_pipeline("flow"),
            main_title="Flow",
            main_lines=lines,
            side_title="Selected",
            side_lines=["현재 방식" if selected == FLOW_BATCH else "이어지는 대화"],
            events=events,
            message="번호=select, s=continue, ?=help",
            main_height=12,
            bottom_height=6,
        )
        command = input("Command > ").strip().lower()
        if command == "?":
            show_help("flow", events)
        elif command == "1":
            selected = FLOW_BATCH
        elif command == "2":
            selected = FLOW_CHAT
        elif command == "s":
            events.append(f"{now()} flow_select    {selected}")
            return selected


def select_mode(settings: AppSettings, modes: list[WorkMode], flow: str, events: list[str]) -> WorkMode:
    available = modes if flow == FLOW_CHAT else [m for m in modes if m.key != "free_chat"]
    selected_index = next((i for i, mode in enumerate(available) if mode.key == settings.active_mode), 0)
    selected_index = min(selected_index, len(available) - 1)
    while True:
        selected = available[selected_index]
        lines = []
        for index, mode in enumerate(available, start=1):
            marker = color(">", Style.YELLOW + Style.BOLD) if index - 1 == selected_index else " "
            lines.append(f"{marker} {index:02d} {mode.name} ({mode.key})")
            lines.extend(f"     {line}" for line in wrap(mode.description, 72)[:2])
        render_dashboard(
            title="AI Requirements Workshop",
            pipeline=base_pipeline("mode"),
            main_title="Detail Mode",
            main_lines=lines,
            side_title="Selected",
            side_lines=[selected.name, selected.key, selected.output_label],
            events=events,
            message="번호=select, s=continue, ?=help",
            main_height=16,
            bottom_height=6,
        )
        command = input("Command > ").strip().lower()
        if command == "?":
            show_help("mode", events)
        elif command == "s":
            save_active_mode(settings, selected)
            events.append(f"{now()} mode_select    {selected.key}")
            return selected
        elif command.isdigit() and 1 <= int(command) <= len(available):
            selected_index = int(command) - 1


def select_personas(settings: AppSettings, all_personas: list[Persona], mode: WorkMode, events: list[str]) -> list[Persona]:
    selected_names = set(get_persona_names_for_mode(settings, mode) or [p.name for p in all_personas])
    while True:
        lines = []
        for index, persona in enumerate(all_personas, start=1):
            mark = color("[x]", Style.GREEN) if persona.name in selected_names else color("[ ]", Style.DIM)
            lines.append(f"{index:02d} {mark} {persona.name:<28} {persona.role} / {persona.focus}")
        render_dashboard(
            title="AI Requirements Workshop",
            pipeline=base_pipeline("persona"),
            main_title="Participants",
            main_lines=lines,
            side_title="Mode",
            side_lines=[mode.name, mode.output_label],
            events=events,
            message="번호=toggle, a=all, r=none, s=save, ?=help",
            main_height=18,
            bottom_height=6,
        )
        command = input("Command > ").strip().lower()
        if command == "?":
            show_help("persona", events, all_personas)
        elif command == "a":
            selected_names = {p.name for p in all_personas}
        elif command == "r":
            selected_names.clear()
        elif command == "s":
            selected = [p for p in all_personas if p.name in selected_names]
            if selected:
                set_id = save_persona_set(settings, selected, mode)
                events.append(f"{now()} persona_save    {mode.key}:{set_id} ({len(selected)})")
                return selected
            events.append(f"{now()} input_error     최소 1개 인격 필요")
        elif command.isdigit() and 1 <= int(command) <= len(all_personas):
            name = all_personas[int(command) - 1].name
            selected_names.remove(name) if name in selected_names else selected_names.add(name)


def collect_topic(mode: WorkMode, personas: list[Persona], events: list[str]) -> str:
    while True:
        render_dashboard(
            title="AI Requirements Workshop",
            pipeline=base_pipeline("topic"),
            main_title="Topic",
            main_lines=["주제를 입력하세요.", "", f"상세 모드: {mode.name}", mode.description, "", "예: 사내 문서 검색과 요약을 도와주는 AI 업무 지원 도구"],
            side_title="Participants",
            side_lines=[p.name for p in personas[:7]],
            events=events,
            message="주제 입력, ?=help",
            main_height=12,
            bottom_height=6,
        )
        topic = input("Topic > ").strip()
        if topic == "?":
            show_help("topic", events, personas)
        elif topic:
            events.append(f"{now()} topic_set      {topic}")
            return topic


def show_search_results(topic: str, search_client: SearchClient, mode: WorkMode, personas: list[Persona], events: list[str]):
    render_dashboard(
        title="AI Requirements Workshop",
        pipeline=base_pipeline("search"),
        main_title="Search",
        main_lines=[f"검색 컨텍스트 수집 중: {topic}", "", f"상세 모드: {mode.name}"],
        side_title="Participants",
        side_lines=[p.name for p in personas[:7]],
        events=events,
        message="검색 중입니다.",
        bottom_height=6,
    )
    results = search_client.search(topic)
    events.append(f"{now()} search_ok      {len(results)} results")
    lines = []
    for index, item in enumerate(results, start=1):
        lines.append(f"{index}. {item.title}")
        lines.extend(f"   {line}" for line in wrap(item.snippet, 80)[:2])
    render_dashboard(
        title="AI Requirements Workshop",
        pipeline=base_pipeline("search"),
        main_title="Search Results",
        main_lines=lines,
        side_title="Mode",
        side_lines=[mode.name, mode.output_label],
        events=events,
        message="Enter=continue, ?=help",
        bottom_height=6,
    )
    command = input("\n계속하려면 Enter를 누르세요. (?=help) ").strip()
    if command == "?":
        show_help("search", events, personas)
    return results


def generate_candidates(topic: str, search_results, mode: WorkMode, personas: list[Persona], events: list[str]) -> list[Requirement]:
    agent = RequirementAgent()
    all_items: list[Requirement] = []
    generated_lines: list[str] = []
    for index, persona in enumerate(personas, start=1):
        render_dashboard(
            title="AI Requirements Workshop",
            pipeline=base_pipeline("generate"),
            main_title="Generate",
            main_lines=generated_lines + ["", color(f"{persona.name} 생성 중", Style.YELLOW + Style.BOLD), persona.focus],
            side_title="Mode",
            side_lines=[mode.name, f"{index}/{len(personas)}"],
            events=events,
            message="생성 중입니다.",
            bottom_height=6,
        )
        before = len(all_items)
        all_items.extend(agent.generate(topic, persona, search_results, mode))
        count = len(all_items) - before
        generated_lines.append(f"{color('OK', Style.GREEN)} {persona.name}: {count}")
        events.append(f"{now()} persona_done  {persona.name} ({count})")
    merged = merge_requirements(all_items)
    events.append(f"{now()} merge_done    {len(all_items)} -> {len(merged)}")
    return merged


def chat_lines(messages: list[ChatMessage], max_lines: int = 16) -> list[str]:
    if not messages:
        return ["아직 대화가 없습니다. 메시지를 입력하거나 / 를 입력해 명령어를 확인하세요."]

    chunks: list[list[str]] = []
    for message in messages[-20:]:
        chunk = [color(f"[{message.speaker}]", Style.CYAN if message.speaker != "User" else Style.YELLOW)]
        chunk.extend(f"  {line}" for line in wrap(message.content, 84)[:5])
        chunks.append(chunk)

    visible: list[str] = []
    clipped = False
    for chunk in reversed(chunks):
        if len(visible) + len(chunk) > max_lines:
            clipped = True
            break
        visible = chunk + visible

    if clipped and visible:
        visible = [color("... 이전 대화는 로그에 저장되어 있습니다.", Style.DIM)] + visible[-(max_lines - 1) :]
    return visible


def command_hints() -> list[str]:
    return ["/ 명령어 표시", "/round 전체 발언", "/ask N 메시지", "/extract 후보 추출", "/review 검토로 이동", "/save 로그 저장", "/quit 종료"]


def write_chat_log(root: Path, topic: str, mode: WorkMode, personas: list[Persona], messages: list[ChatMessage], path: Path | None = None) -> Path:
    log_dir = root / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    path = path or log_dir / f"chat-{datetime.now().strftime('%Y%m%d-%H%M%S')}.md"
    lines = [f"# {topic} 대화 로그", "", f"- 작성일: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", f"- 상세 모드: {mode.name}", f"- 참여자: {', '.join(p.name for p in personas)}", ""]
    for message in messages:
        lines.extend([f"## {message.speaker}", "", message.content, ""])
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def extract_chat_candidates(messages: list[ChatMessage], mode: WorkMode) -> list[Requirement]:
    items = []
    for index, message in enumerate([m for m in messages if m.speaker != "User"][-12:], start=1):
        title = message.content.strip().split(".")[0][:36] or f"대화 후보 {index}"
        items.append(
            Requirement(
                id=f"REQ-{index:03d}",
                title=title,
                description=message.content,
                category=Category.FUNCTIONAL if mode.key != "risk_review" else Category.RISK,
                priority=Priority.COULD if mode.key in {"brainstorm", "free_chat"} else Priority.SHOULD,
                source_personas=[message.speaker],
                rationale=f"{mode.name} 대화 중 추출됨",
            )
        )
    return items


def chat_room(root: Path, topic: str, mode: WorkMode, personas: list[Persona], events: list[str]) -> list[Requirement]:
    agent = RequirementAgent()
    messages: list[ChatMessage] = []
    hints: str | list[str] = "메시지를 입력하세요. / 입력 시 명령어 표시"
    log_path: Path | None = None
    while True:
        render_dashboard(
            title="AI Requirements Workshop",
            pipeline=base_pipeline("chat"),
            main_title=f"{mode.name} Conversation",
            main_lines=chat_lines(messages),
            side_title="Participants",
            side_lines=[f"{i+1}. {p.name}" for i, p in enumerate(personas[:12])],
            events=events,
            message=hints,
            main_height=20,
            bottom_height=6,
        )
        command = input("Message > ").strip()
        if not command:
            continue
        if command == "/":
            hints = command_hints()
            continue
        if command == "/quit":
            if messages:
                write_chat_log(root, topic, mode, personas, messages, log_path)
            return []
        if command == "/save":
            log_path = write_chat_log(root, topic, mode, personas, messages, log_path)
            events.append(f"{now()} chat_saved    {log_path.name}")
            hints = f"저장됨: {log_path.name}"
            continue
        if command in {"/extract", "/review"}:
            log_path = write_chat_log(root, topic, mode, personas, messages, log_path)
            events.append(f"{now()} chat_extract  {len(messages)} messages")
            return extract_chat_candidates(messages, mode)
        if command == "/round":
            prompt = "현재까지의 대화에서 다음 아이디어나 우려를 하나만 제안해주세요."
            messages.append(ChatMessage("User", prompt))
            speakers = personas
        elif command.startswith("/ask "):
            parts = command.split(maxsplit=2)
            if len(parts) < 3 or not parts[1].isdigit() or not (1 <= int(parts[1]) <= len(personas)):
                hints = "/ask N 메시지 형식으로 입력하세요."
                continue
            prompt = parts[2]
            messages.append(ChatMessage("User", prompt))
            speakers = [personas[int(parts[1]) - 1]]
        else:
            prompt = command
            messages.append(ChatMessage("User", prompt))
            speakers = personas

        for persona in speakers:
            render_dashboard(
                title="AI Requirements Workshop",
                pipeline=base_pipeline("chat"),
                main_title=f"{mode.name} Conversation",
                main_lines=chat_lines(messages, max_lines=14) + ["", color(f"{persona.name} 응답 중...", Style.YELLOW)],
                side_title="Participants",
                side_lines=[p.name for p in personas[:10]],
                events=events,
                message="응답 생성 중입니다.",
                main_height=20,
                bottom_height=6,
            )
            messages.append(agent.chat(topic, persona, mode, messages, prompt))
        log_path = write_chat_log(root, topic, mode, personas, messages, log_path)
        events.append(f"{now()} chat_saved    {log_path.name}")
        hints = "메시지를 입력하세요. / 입력 시 명령어 표시"


def review_requirements(requirements: list[Requirement], mode: WorkMode, personas: list[Persona], events: list[str]) -> None:
    cursor = 0
    while True:
        start = max(0, cursor - 5)
        end = min(len(requirements), start + 11)
        lines = []
        for index in range(start, end):
            item = requirements[index]
            pointer = color(">", Style.YELLOW + Style.BOLD) if index == cursor else " "
            status = color("ACCEPT", Style.GREEN) if item.accepted else color("REJECT", Style.RED)
            lines.append(f"{pointer} {index + 1:02d} {status} {item.id} {item.priority.value:<6} {item.title}")
        current = requirements[cursor]
        render_dashboard(
            title="AI Requirements Workshop",
            pipeline=base_pipeline("review"),
            main_title=f"{mode.output_label} Review",
            main_lines=lines,
            side_title="Current",
            side_lines=[current.id, current.title, f"accepted: {current.accepted}"],
            events=events,
            message="번호=toggle, n/p=move, a/r=all, d=detail, s=save, ?=help",
            main_height=17,
            bottom_height=6,
        )
        command = input("Command > ").strip().lower()
        if command == "?":
            show_help("review", events, personas)
        elif command == "s":
            events.append(f"{now()} review_done   {sum(1 for r in requirements if r.accepted)}/{len(requirements)}")
            return
        elif command == "n":
            cursor = min(len(requirements) - 1, cursor + 1)
        elif command == "p":
            cursor = max(0, cursor - 1)
        elif command == "a":
            for item in requirements:
                item.accepted = True
        elif command == "r":
            for item in requirements:
                item.accepted = False
        elif command == "d":
            render_dashboard("AI Requirements Workshop", base_pipeline("review"), "Detail", wrap(current.description, 84), "Current", [current.id], events, "Enter=back", main_height=16, bottom_height=6)
            pause()
        elif command.isdigit() and 1 <= int(command) <= len(requirements):
            cursor = int(command) - 1
            requirements[cursor].accepted = not requirements[cursor].accepted


def main() -> int:
    configure_console()
    settings = load_settings()
    load_env_file(settings.root_dir)
    events = [f"{now()} app_start"]
    try:
        modes = load_modes(settings.modes_dir)
        personas_all = load_personas(settings.personas_dir)
        flow = select_flow(events)
        mode = select_mode(settings, modes, flow, events)
        personas = select_personas(settings, personas_all, mode, events)
        topic = collect_topic(mode, personas, events)
        if flow == FLOW_CHAT:
            requirements = chat_room(settings.root_dir, topic, mode, personas, events)
            if not requirements:
                return 0
        else:
            search_results = show_search_results(topic, SearchClient(), mode, personas, events)
            requirements = generate_candidates(topic, search_results, mode, personas, events)

        review_requirements(requirements, mode, personas, events)
        path = write_requirements_document(topic, mode, requirements, [], settings.root_dir / "docs")
        events.append(f"{now()} document_ok   {path.name}")
        render_dashboard(
            "AI Requirements Workshop",
            base_pipeline("document"),
            "Done",
            [color("문서가 저장되었습니다.", Style.GREEN + Style.BOLD), "", str(path)],
            "Mode",
            [mode.name, mode.output_label],
            events,
            "완료되었습니다.",
            bottom_height=6,
        )
        return 0
    except KeyboardInterrupt:
        print("\n중단되었습니다.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
