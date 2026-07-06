from __future__ import annotations

import sys
from datetime import datetime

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
from .models import Persona, Requirement, WorkMode, merge_requirements
from .search import SearchClient
from .ui import Style, color, render_dashboard, wrap


def configure_console() -> None:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def now() -> str:
    return datetime.now().strftime("%H:%M:%S")


def pause(message: str = "계속하려면 Enter를 누르세요.") -> None:
    input(f"\n{message}")


def base_pipeline(stage: str) -> list[tuple[str, str, str]]:
    rows = [
        ("mode", "WAIT", "작업 모드 선택"),
        ("persona", "WAIT", "인격 세트 선택"),
        ("topic", "WAIT", "개발 주제 입력"),
        ("search", "WAIT", "검색 컨텍스트 수집"),
        ("generate", "WAIT", "인격별 후보 생성"),
        ("review", "WAIT", "채택/제외 결정"),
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


def help_lines(stage: str) -> list[str]:
    common = ["?     현재 화면 도움말", "Ctrl+C 프로그램 중단"]
    by_stage = {
        "mode": [
            "번호  해당 작업 모드 선택",
            "s     현재 선택한 모드로 다음 단계 이동",
            "",
            "모드는 modes 폴더의 .ini 파일에서 읽습니다.",
            "예: 요구사항 정리, 브레인스토밍, 리스크 검토",
        ],
        "persona": [
            "번호  해당 인격 사용/미사용 전환",
            "a     모든 인격 사용",
            "r     모든 인격 미사용",
            "s     선택한 인격 세트를 저장하고 다음 단계로 이동",
            "",
            "최소 1개 이상의 인격을 선택해야 합니다.",
        ],
        "topic": [
            "주제를 문장으로 입력하고 Enter를 누릅니다.",
            "예: 사내 문서 검색과 요약을 도와주는 AI 업무 지원 도구",
            "",
            "이 주제는 검색 컨텍스트와 AI 인격별 후보 생성에 사용됩니다.",
        ],
        "search": [
            "검색 결과를 확인한 뒤 Enter를 누르면 다음 단계로 이동합니다.",
            "SERPAPI_API_KEY가 있으면 실제 검색을 사용합니다.",
            "키가 없으면 오프라인 샘플 컨텍스트를 사용합니다.",
        ],
        "generate": [
            "AI 인격별 후보 생성 진행 상태를 확인합니다.",
            "로컬 AI 사용 시 인격 수만큼 시간이 걸릴 수 있습니다.",
            "완료 화면에서 Enter를 누르면 검토 단계로 이동합니다.",
        ],
        "review": [
            "번호  해당 항목 채택/제외 전환",
            "n     다음 항목으로 이동",
            "p     이전 항목으로 이동",
            "a     전체 채택",
            "r     전체 제외",
            "d     현재 항목 상세 보기",
            "s     최종 문서 저장",
        ],
        "detail": [
            "현재 항목의 설명, 근거, 제안 인격을 확인합니다.",
            "Enter를 누르면 검토 화면으로 돌아갑니다.",
        ],
    }
    return by_stage.get(stage, []) + [""] + common


def show_help(stage: str, events: list[str], personas: list[Persona] | None = None) -> None:
    render_dashboard(
        title="AI Requirements Workshop",
        pipeline=base_pipeline(stage if stage != "detail" else "review"),
        main_title=f"Help: {stage}",
        main_lines=help_lines(stage),
        side_title="Personas",
        side_lines=[persona.name for persona in (personas or [])[:7]],
        events=events,
        message="Enter를 누르면 이전 화면으로 돌아갑니다.",
        main_height=16,
        bottom_height=8,
    )
    pause()


def wait_with_help(stage: str, events: list[str], personas: list[Persona], message: str = "계속하려면 Enter를 누르세요.") -> None:
    command = input(f"\n{message} (?=help) ").strip().lower()
    if command == "?":
        events.append(f"{now()} help           {stage}")
        show_help(stage, events, personas)


def select_mode(settings: AppSettings, modes: list[WorkMode], events: list[str]) -> WorkMode:
    selected_index = next((i for i, mode in enumerate(modes) if mode.key == settings.active_mode), 0)

    while True:
        lines = []
        for index, mode in enumerate(modes, start=1):
            marker = color(">", Style.YELLOW + Style.BOLD) if index - 1 == selected_index else " "
            lines.append(f"{marker} {index:02d} {mode.name} ({mode.key})")
            lines.extend(f"     {line}" for line in wrap(mode.description, 70)[:2])

        selected = modes[selected_index]
        render_dashboard(
            title="AI Requirements Workshop",
            pipeline=base_pipeline("mode"),
            main_title="Mode",
            main_lines=lines,
            side_title="Selected",
            side_lines=[selected.name, selected.key, selected.output_label],
            events=events,
            message="번호=select, s=continue, ?=help",
            main_height=16,
            bottom_height=8,
        )

        command = input("Command > ").strip().lower()
        if command == "?":
            events.append(f"{now()} help           mode")
            show_help("mode", events)
            continue
        if command == "s":
            save_active_mode(settings, selected)
            settings.active_mode = selected.key
            events.append(f"{now()} mode_select    {selected.key}")
            return selected
        if command.isdigit():
            index = int(command) - 1
            if 0 <= index < len(modes):
                selected_index = index
                events.append(f"{now()} mode_focus     {modes[index].key}")
                continue
        events.append(f"{now()} input_help      ?를 입력하면 도움말을 볼 수 있습니다.")


def select_personas(settings: AppSettings, all_personas: list[Persona], mode: WorkMode, events: list[str]) -> list[Persona]:
    selected_names = set(get_persona_names_for_mode(settings, mode) or [persona.name for persona in all_personas])

    while True:
        lines = []
        for index, persona in enumerate(all_personas, start=1):
            mark = color("[x]", Style.GREEN) if persona.name in selected_names else color("[ ]", Style.DIM)
            lines.append(f"{index:02d} {mark} {persona.name:<28} {persona.role} / {persona.focus}")

        render_dashboard(
            title="AI Requirements Workshop",
            pipeline=base_pipeline("persona"),
            main_title="Persona Set",
            main_lines=lines,
            side_title="Mode",
            side_lines=[mode.name, mode.description],
            events=events,
            message="번호=toggle, a=all, r=none, s=save, ?=help",
            main_height=18,
            bottom_height=8,
        )

        command = input("Command > ").strip().lower()
        if command == "?":
            events.append(f"{now()} help           persona")
            show_help("persona", events, all_personas)
            continue
        if command == "s":
            selected = [persona for persona in all_personas if persona.name in selected_names]
            if selected:
                set_id = save_persona_set(settings, selected, mode)
                events.append(f"{now()} persona_save    {mode.key}:{set_id} ({len(selected)})")
                return selected
            events.append(f"{now()} input_error      최소 1개 이상의 인격 필요")
            continue
        if command == "a":
            selected_names = {persona.name for persona in all_personas}
            events.append(f"{now()} persona_select  all")
            continue
        if command == "r":
            selected_names.clear()
            events.append(f"{now()} persona_select  none")
            continue
        if command.isdigit():
            index = int(command) - 1
            if 0 <= index < len(all_personas):
                name = all_personas[index].name
                if name in selected_names:
                    selected_names.remove(name)
                    events.append(f"{now()} persona_off     {name}")
                else:
                    selected_names.add(name)
                    events.append(f"{now()} persona_on      {name}")
                continue
        events.append(f"{now()} input_help      ?를 입력하면 도움말을 볼 수 있습니다.")


def collect_topic(settings: AppSettings, mode: WorkMode, personas: list[Persona], events: list[str]) -> str:
    while True:
        render_dashboard(
            title="AI Requirements Workshop",
            pipeline=base_pipeline("topic"),
            main_title="Chat",
            main_lines=[
                color("프로그램 개발 주제를 입력하세요.", Style.BOLD),
                "",
                f"현재 모드: {mode.name}",
                f"모드 설명: {mode.description}",
                "",
                "예: 사내 문서 검색과 요약을 도와주는 AI 업무 지원 도구",
            ],
            side_title="Personas",
            side_lines=[f"{len(personas)} selected", settings.active_persona_set],
            events=events,
            message="주제를 입력하세요. ?=help",
        )
        topic = input("Topic > ").strip()
        if topic == "?":
            events.append(f"{now()} help           topic")
            show_help("topic", events, personas)
            continue
        if topic:
            events.append(f"{now()} topic_set       {topic}")
            return topic
        events.append(f"{now()} input_error      주제는 비워둘 수 없습니다.")


def show_search_results(topic: str, search_client: SearchClient, mode: WorkMode, personas: list[Persona], events: list[str]):
    render_dashboard(
        title="AI Requirements Workshop",
        pipeline=base_pipeline("search"),
        main_title="Search",
        main_lines=[f"검색 컨텍스트 수집 중: {topic}", "", f"작업 모드: {mode.name}"],
        side_title="Personas",
        side_lines=[persona.name for persona in personas[:7]],
        events=events,
        message="검색 컨텍스트를 수집하는 중입니다.",
    )
    results = search_client.search(topic)
    events.append(f"{now()} search_ok       {len(results)} results")
    lines = []
    for index, item in enumerate(results, start=1):
        lines.append(f"{index}. {item.title}")
        lines.extend(f"   {line}" for line in wrap(item.snippet, 80)[:2])
        lines.append(f"   {color(item.url, Style.DIM)}")
    render_dashboard(
        title="AI Requirements Workshop",
        pipeline=base_pipeline("search"),
        main_title="Search Results",
        main_lines=lines,
        side_title="Mode",
        side_lines=[mode.name, mode.output_label],
        events=events,
        message="검색 내용을 확인하세요. Enter=continue, ?=help",
    )
    wait_with_help("search", events, personas)
    return results


def generate_requirements(
    topic: str,
    search_results,
    mode: WorkMode,
    personas: list[Persona],
    events: list[str],
) -> list[Requirement]:
    agent = RequirementAgent()
    all_items: list[Requirement] = []
    generated_lines: list[str] = []

    for index, persona in enumerate(personas, start=1):
        render_dashboard(
            title="AI Requirements Workshop",
            pipeline=base_pipeline("generate"),
            main_title="Chat",
            main_lines=generated_lines + [
                "",
                color(f"Generating with {persona.name}", Style.YELLOW + Style.BOLD),
                f"mode: {mode.name}",
                f"role: {persona.role}",
                f"focus: {persona.focus}",
            ],
            side_title="Mode",
            side_lines=[mode.name, mode.output_label, f"{index}/{len(personas)}"],
            events=events,
            message="로컬 AI는 인격별로 시간이 걸릴 수 있습니다.",
        )
        before = len(all_items)
        all_items.extend(agent.generate(topic, persona, search_results, mode))
        count = len(all_items) - before
        generated_lines.append(f"{color('OK', Style.GREEN)} {persona.name}: {count} candidates")
        events.append(f"{now()} persona_done   {persona.name} ({count})")

    merged = merge_requirements(all_items)
    events.append(f"{now()} merge_done     {len(all_items)} -> {len(merged)}")
    render_dashboard(
        title="AI Requirements Workshop",
        pipeline=base_pipeline("generate"),
        main_title="Generated Candidates",
        main_lines=generated_lines + ["", f"중복 정리: {len(all_items)}개 -> {len(merged)}개"],
        side_title="Mode",
        side_lines=[mode.name, mode.output_label],
        events=events,
        message="생성이 끝났습니다. Enter=continue, ?=help",
    )
    wait_with_help("generate", events, personas)
    return merged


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
        accepted_count = sum(1 for item in requirements if item.accepted)
        render_dashboard(
            title="AI Requirements Workshop",
            pipeline=base_pipeline("review"),
            main_title=f"{mode.output_label} Review",
            main_lines=lines,
            side_title="Current",
            side_lines=[
                current.id,
                current.title,
                f"priority: {current.priority.value}",
                f"category: {current.category.value}",
                f"accepted: {current.accepted}",
                f"{accepted_count}/{len(requirements)} accepted",
            ],
            events=events,
            message="번호=toggle, n/p=move, d=detail, s=save, ?=help",
            main_height=17,
            bottom_height=8,
        )

        command = input("Command > ").strip().lower()
        if command == "?":
            events.append(f"{now()} help           review")
            show_help("review", events, personas)
            continue
        if command == "s":
            events.append(f"{now()} review_done    {accepted_count}/{len(requirements)} accepted")
            return
        if command == "n":
            cursor = min(len(requirements) - 1, cursor + 1)
            continue
        if command == "p":
            cursor = max(0, cursor - 1)
            continue
        if command == "a":
            for item in requirements:
                item.accepted = True
            events.append(f"{now()} accept_all     {len(requirements)}")
            continue
        if command == "r":
            for item in requirements:
                item.accepted = False
            events.append(f"{now()} reject_all     {len(requirements)}")
            continue
        if command == "d":
            show_detail(current, personas, events)
            continue
        if command.isdigit():
            selected = int(command) - 1
            if 0 <= selected < len(requirements):
                cursor = selected
                requirements[cursor].accepted = not requirements[cursor].accepted
                events.append(f"{now()} toggle         {requirements[cursor].id}")
                continue
        events.append(f"{now()} input_help      ?를 입력하면 도움말을 볼 수 있습니다.")


def show_detail(item: Requirement, personas: list[Persona], events: list[str]) -> None:
    lines = [
        f"{item.id}. {item.title}",
        "",
        f"상태: {'채택' if item.accepted else '제외'}",
        f"구분: {item.category.value}",
        f"우선순위: {item.priority.value}",
        f"제안 인격: {', '.join(item.source_personas)}",
        "",
        "설명:",
    ]
    lines.extend(wrap(item.description, 84))
    if item.rationale:
        lines.extend(["", "근거:"])
        lines.extend(wrap(item.rationale, 84))

    render_dashboard(
        title="AI Requirements Workshop",
        pipeline=base_pipeline("review"),
        main_title="Candidate Detail",
        main_lines=lines,
        side_title="Personas",
        side_lines=[persona.name for persona in personas[:7]],
        events=events,
        message="Enter=back, ?=help",
    )
    command = input("\n계속하려면 Enter를 누르세요. (?=help) ").strip().lower()
    if command == "?":
        events.append(f"{now()} help           detail")
        show_help("detail", events, personas)


def main() -> int:
    configure_console()
    settings = load_settings()
    load_env_file(settings.root_dir)
    events = [f"{now()} app_start      config={settings.active_persona_set}"]

    try:
        modes = load_modes(settings.modes_dir)
        if not modes:
            print("modes 폴더에서 사용할 작업 모드를 찾지 못했습니다.")
            return 1

        all_personas = load_personas(settings.personas_dir)
        if not all_personas:
            print("personas 폴더에서 사용할 인격을 찾지 못했습니다.")
            return 1

        mode = select_mode(settings, modes, events)
        personas = select_personas(settings, all_personas, mode, events)
        topic = collect_topic(settings, mode, personas, events)
        search_results = show_search_results(topic, SearchClient(), mode, personas, events)
        requirements = generate_requirements(topic, search_results, mode, personas, events)
        review_requirements(requirements, mode, personas, events)
        path = write_requirements_document(topic, mode, requirements, search_results, settings.root_dir / "docs")
        events.append(f"{now()} document_ok    {path.name}")
        render_dashboard(
            title="AI Requirements Workshop",
            pipeline=base_pipeline("document"),
            main_title="Done",
            main_lines=[color("문서가 저장되었습니다.", Style.GREEN + Style.BOLD), "", str(path)],
            side_title="Mode",
            side_lines=[mode.name, mode.output_label],
            events=events,
            message="완료되었습니다.",
        )
        return 0
    except KeyboardInterrupt:
        print("\n중단되었습니다.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
