from __future__ import annotations

from datetime import datetime
from pathlib import Path

from .models import Requirement, SearchResult, WorkMode


def write_requirements_document(
    topic: str,
    mode: WorkMode,
    requirements: list[Requirement],
    search_results: list[SearchResult],
    output_dir: Path,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"requirements-{datetime.now().strftime('%Y%m%d-%H%M%S')}.md"
    accepted = [item for item in requirements if item.accepted]

    lines = [
        f"# {topic} {mode.name} 문서",
        "",
        f"- 작성일: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- 작업 모드: {mode.name}",
        f"- 모드 설명: {mode.description}",
        f"- 채택 항목 수: {len(accepted)}",
        "",
        "## 1. 목적",
        "",
        f"이 문서는 '{topic}' 주제에 대해 '{mode.name}' 모드로 정리한 최종 채택 항목을 정의한다.",
        "",
        "## 2. 검색 및 참고 컨텍스트",
        "",
    ]

    for item in search_results:
        lines.append(f"- [{item.title}]({item.url}): {item.snippet}")

    lines.extend(["", f"## 3. 최종 {mode.output_label}", ""])
    for item in accepted:
        personas = ", ".join(item.source_personas)
        lines.extend(
            [
                f"### {item.id}. {item.title}",
                "",
                f"- 구분: {item.category.value}",
                f"- 우선순위: {item.priority.value}",
                f"- 제안 인격: {personas}",
                f"- 설명: {item.description}",
            ]
        )
        if item.rationale:
            lines.append(f"- 근거: {item.rationale}")
        lines.append("")

    lines.extend(["## 4. 제외된 항목", ""])
    rejected = [item for item in requirements if not item.accepted]
    if not rejected:
        lines.append("- 없음")
    else:
        for item in rejected:
            lines.append(f"- {item.id}. {item.title}")

    path.write_text("\n".join(lines), encoding="utf-8")
    return path
