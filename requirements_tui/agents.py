from __future__ import annotations

import json
import os
import urllib.request

from .models import Category, Persona, Priority, Requirement, SearchResult, WorkMode


class RequirementAgent:
    def generate(
        self,
        topic: str,
        persona: Persona,
        search_results: list[SearchResult],
        mode: WorkMode,
    ) -> list[Requirement]:
        provider = os.getenv("AI_PROVIDER", "demo").strip().lower()
        if provider in {"openai", "local"}:
            try:
                return self._openai_compatible(topic, persona, search_results, mode, provider)
            except Exception:
                return self._fallback(topic, persona, search_results, mode)
        return self._fallback(topic, persona, search_results, mode)

    def _openai_compatible(
        self,
        topic: str,
        persona: Persona,
        search_results: list[SearchResult],
        mode: WorkMode,
        provider: str,
    ) -> list[Requirement]:
        if provider == "local":
            base_url = os.getenv("LOCAL_AI_BASE_URL", "http://127.0.0.1:8000/v1").rstrip("/")
            api_key = os.getenv("LOCAL_AI_API_KEY", "local-key")
            model = os.getenv("LOCAL_AI_MODEL", "local-model")
        else:
            base_url = "https://api.openai.com/v1"
            api_key = os.getenv("OPENAI_API_KEY", "")
            model = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

        if not api_key:
            raise RuntimeError("API key is missing")

        context = "\n".join(
            f"- {item.title}: {item.snippet} ({item.url})" for item in search_results
        )
        prompt = f"""
You are {persona.name}, {persona.role}. Focus on {persona.focus}.

Work mode:
- Name: {mode.name}
- Description: {mode.description}
- Instruction: {mode.prompt}

Topic: {topic}

Search context:
{context}

Create 5 concise candidates suitable for this work mode.
Return only a JSON array. Do not wrap it in markdown.
[
  {{
    "title": "...",
    "description": "...",
    "category": "Functional|Non-functional|UX|Integration|Risk",
    "priority": "Must|Should|Could",
    "rationale": "..."
  }}
]
"""
        payload = {
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": "You create structured software planning candidates and return valid JSON only.",
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.4 if mode.key == "brainstorm" else 0.3,
        }
        request = urllib.request.Request(
            f"{base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.loads(response.read().decode("utf-8"))

        rows = self._load_json_rows(data["choices"][0]["message"]["content"])
        return [
            Requirement(
                id="",
                title=str(row["title"]),
                description=str(row["description"]),
                category=Category(str(row["category"])),
                priority=Priority(str(row["priority"])),
                source_personas=[persona.name],
                rationale=str(row.get("rationale", "")),
            )
            for row in rows
        ]

    def _load_json_rows(self, content: str) -> list[dict]:
        cleaned = content.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`").strip()
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:].strip()

        try:
            rows = json.loads(cleaned)
        except json.JSONDecodeError:
            start = cleaned.find("[")
            end = cleaned.rfind("]")
            if start < 0 or end < start:
                raise
            rows = json.loads(cleaned[start : end + 1])

        if not isinstance(rows, list):
            raise ValueError("AI response must be a JSON array")
        return rows

    def _fallback(
        self,
        topic: str,
        persona: Persona,
        search_results: list[SearchResult],
        mode: WorkMode,
    ) -> list[Requirement]:
        context_note = search_results[0].title if search_results else "offline context"
        rows = self._mode_templates(topic, mode, persona)
        return [
            Requirement(
                id="",
                title=title,
                description=description,
                category=category,
                priority=priority,
                source_personas=[persona.name],
                rationale=f"{mode.name} 모드에서 {persona.role} 관점으로 제안됨. 참고 컨텍스트: {context_note}",
            )
            for title, description, category, priority in rows
        ]

    def _mode_templates(self, topic: str, mode: WorkMode, persona: Persona):
        if mode.key == "brainstorm":
            return [
                (
                    f"{persona.name} 아이디어",
                    f"'{topic}'에 대해 {persona.focus} 관점에서 실험해볼 수 있는 아이디어를 제안한다.",
                    Category.FUNCTIONAL,
                    Priority.COULD,
                ),
                (
                    "차별화 가능성",
                    "기존 접근과 다른 사용자 가치, 자동화 수준, 협업 방식의 차별화 가능성을 탐색한다.",
                    Category.UX,
                    Priority.COULD,
                ),
                (
                    "빠른 검증 실험",
                    "작게 만들어 검증할 수 있는 MVP 실험과 성공 기준을 정의한다.",
                    Category.NON_FUNCTIONAL,
                    Priority.SHOULD,
                ),
            ]
        if mode.key == "risk_review":
            return [
                (
                    f"{persona.name} 리스크",
                    f"'{topic}'에 대해 {persona.focus} 관점에서 실패 가능성과 영향도를 검토한다.",
                    Category.RISK,
                    Priority.MUST,
                ),
                (
                    "완화 방안",
                    "발견된 위험을 낮추기 위한 기술적, 운영적, 정책적 대응 요구를 정의한다.",
                    Category.RISK,
                    Priority.SHOULD,
                ),
                (
                    "승인 필요 지점",
                    "보안, 법무, 데이터, 운영 승인 또는 의사결정이 필요한 지점을 식별한다.",
                    Category.INTEGRATION,
                    Priority.SHOULD,
                ),
            ]
        return [
            (
                f"{persona.name} 관점 요구사항",
                f"'{topic}'에 대해 {persona.focus} 관점에서 검증 가능한 요구사항 후보를 생성해야 한다.",
                Category.FUNCTIONAL,
                Priority.SHOULD,
            ),
            (
                "검토 가능한 설명",
                "각 후보는 사용자가 채택 또는 제외를 판단할 수 있도록 근거와 기대 효과를 포함해야 한다.",
                Category.UX,
                Priority.SHOULD,
            ),
            (
                "문서화 기준",
                "채택된 항목은 우선순위, 구분, 제안 인격, 근거와 함께 최종 문서에 저장되어야 한다.",
                Category.NON_FUNCTIONAL,
                Priority.MUST,
            ),
        ]
