from __future__ import annotations

import json
import os
import re
import urllib.request

from .models import Category, ChatMessage, Persona, Priority, Requirement, SearchResult, WorkMode


LANGUAGE_ENV = "AI_LANGUAGE_FORCE"


def _normalize_language(value: str) -> str:
    raw = value.strip()
    lower = raw.lower()
    aliases = {
        "ko": "Korean",
        "kor": "Korean",
        "korean": "Korean",
        "한국어": "Korean",
        "en": "English",
        "eng": "English",
        "english": "English",
        "영어": "English",
        "ja": "Japanese",
        "jpn": "Japanese",
        "japanese": "Japanese",
        "일본어": "Japanese",
        "zh": "Chinese",
        "zho": "Chinese",
        "chi": "Chinese",
        "chinese": "Chinese",
        "中文": "Chinese",
        "중국어": "Chinese",
    }
    return aliases.get(lower, raw)


def _detect_language(*texts: str) -> str:
    sample = " ".join(texts)
    scores = {
        "Korean": len(re.findall(r"[\uac00-\ud7a3]", sample)),
        "Japanese": len(re.findall(r"[\u3040-\u30ff]", sample)),
        "Chinese": len(re.findall(r"[\u4e00-\u9fff]", sample)),
        "English": len(re.findall(r"[A-Za-z]", sample)),
    }
    language = max(scores, key=scores.get)
    if scores[language] == 0:
        return "English"
    return language


def _resolve_language(*texts: str) -> str:
    forced = os.getenv(LANGUAGE_ENV, "auto").strip()
    if not forced or forced.lower() == "auto":
        return _detect_language(*texts)
    return _normalize_language(forced)


def _language_instruction(language: str) -> str:
    normalized = _normalize_language(language)
    return {
        "Korean": "한국어로만 답변하세요. 영어 설명, 사고 과정, <think> 태그를 출력하지 마세요.",
        "English": "Reply in English only. Do not output reasoning or <think> tags.",
        "Japanese": "日本語のみで答えてください。推論過程や <think> タグは出力しないでください。",
        "Chinese": "请只用中文回答。不要输出推理过程或 <think> 标签。",
    }.get(
        normalized,
        f"Reply in {normalized} only. Do not output reasoning or <think> tags.",
    )


def _fallback_chat_message(language: str, topic: str, persona: Persona) -> str:
    normalized = _normalize_language(language)
    text = {
        "Korean": f"{persona.role} 관점에서는 '{topic}'에서 {persona.focus}를 먼저 보겠습니다. 방금 메시지를 실행 가능한 다음 질문이나 후보로 한 단계 더 구체화하는 것이 좋겠습니다.",
        "English": f"From a {persona.role} perspective, I would first look at {persona.focus} for '{topic}'. It would be better to turn the last message into one concrete next question or candidate.",
        "Japanese": f"{persona.role} の観点では、'{topic}' ではまず {persona.focus} を確認します。さきほどの内容は、次の具体的な質問か候補に一段絞るとよいです。",
        "Chinese": f"从{persona.role}的角度来看，在“{topic}”中应先关注{persona.focus}。刚才的内容最好进一步具体化为一个下一步问题或候选项。",
    }
    return text.get(
        normalized,
        f"From a {persona.role} perspective, I would first look at {persona.focus} for '{topic}'. It would be better to turn the last message into one concrete next question or candidate.",
    )


def _pick_text(language: str, ko: str, en: str, ja: str, zh: str) -> str:
    normalized = _normalize_language(language)
    return {
        "Korean": ko,
        "English": en,
        "Japanese": ja,
        "Chinese": zh,
    }.get(normalized, en)


class RequirementAgent:
    def chat(
        self,
        topic: str,
        persona: Persona,
        mode: WorkMode,
        history: list[ChatMessage],
        user_message: str,
    ) -> ChatMessage:
        provider = os.getenv("AI_PROVIDER", "demo").strip().lower()
        language = _resolve_language(
            topic,
            mode.name,
            mode.description,
            mode.prompt,
            user_message,
            " ".join(m.content for m in history[-4:]),
        )
        if provider in {"openai", "local"}:
            try:
                return ChatMessage(
                    speaker=persona.name,
                    content=self._chat_openai_compatible(
                        topic,
                        persona,
                        mode,
                        history,
                        user_message,
                        provider,
                        language,
                    ),
                )
            except Exception:
                pass
        return ChatMessage(speaker=persona.name, content=_fallback_chat_message(language, topic, persona))

    def generate(
        self,
        topic: str,
        persona: Persona,
        search_results: list[SearchResult],
        mode: WorkMode,
    ) -> list[Requirement]:
        provider = os.getenv("AI_PROVIDER", "demo").strip().lower()
        language = _resolve_language(
            topic,
            mode.name,
            mode.description,
            mode.prompt,
            " ".join(item.title for item in search_results[:4]),
        )
        if provider in {"openai", "local"}:
            try:
                return self._openai_compatible(topic, persona, search_results, mode, provider, language)
            except Exception:
                return self._fallback(topic, persona, search_results, mode, language)
        return self._fallback(topic, persona, search_results, mode, language)

    def _openai_compatible(
        self,
        topic: str,
        persona: Persona,
        search_results: list[SearchResult],
        mode: WorkMode,
        provider: str,
        language: str,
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

        context = "\n".join(f"- {item.title}: {item.snippet} ({item.url})" for item in search_results)
        prompt = f"""
You are {persona.name}, {persona.role}. Focus on {persona.focus}.

Work mode:
- Name: {mode.name}
- Description: {mode.description}
- Instruction: {mode.prompt}

Target language:
{language}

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
                    "content": (
                        "You create structured software planning candidates and return valid JSON only. "
                        f"{_language_instruction(language)}"
                    ),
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

    def _chat_openai_compatible(
        self,
        topic: str,
        persona: Persona,
        mode: WorkMode,
        history: list[ChatMessage],
        user_message: str,
        provider: str,
        language: str,
    ) -> str:
        if provider == "local":
            base_url = os.getenv("LOCAL_AI_BASE_URL", "http://127.0.0.1:8000/v1").rstrip("/")
            api_key = os.getenv("LOCAL_AI_API_KEY", "local-key")
            model = os.getenv("LOCAL_AI_MODEL", "local-model")
        else:
            base_url = "https://api.openai.com/v1"
            api_key = os.getenv("OPENAI_API_KEY", "")
            model = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

        compact_history = "\n".join(f"{m.speaker}: {m.content}" for m in history[-12:])
        prompt = f"""
Topic: {topic}
Mode: {mode.name}
Mode instruction: {mode.prompt}

You are {persona.name}, {persona.role}.
Focus: {persona.focus}

Conversation so far:
{compact_history}

User message:
{user_message}

Language policy:
{_language_instruction(language)}

Keep it concise. Add one concrete idea, concern, or next question.
"""
        payload = {
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are participating in a multi-persona product planning chat. "
                        f"{_language_instruction(language)}"
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.5,
        }
        if provider == "local":
            payload["chat_template_kwargs"] = {"enable_thinking": False}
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
        return self._clean_chat_content(str(data["choices"][0]["message"]["content"]))

    def _clean_chat_content(self, content: str) -> str:
        cleaned = content.strip()
        cleaned = re.sub(r"<think>.*?</think>", "", cleaned, flags=re.DOTALL | re.IGNORECASE).strip()
        if cleaned.lower().startswith("<think>"):
            marker = "\n\n"
            cleaned = cleaned.split(marker, 1)[1].strip() if marker in cleaned else ""
        if (cleaned.startswith('"') and cleaned.endswith('"')) or (cleaned.startswith("'") and cleaned.endswith("'")):
            cleaned = cleaned[1:-1].strip()
        return cleaned or "한국어로 다시 정리하면, 지금 주제에서 다음으로 확인할 핵심 질문을 하나 정하고 그 답을 기준으로 후보를 좁히는 것이 좋겠습니다."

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
        language: str,
    ) -> list[Requirement]:
        context_note = search_results[0].title if search_results else "offline context"
        rows = self._mode_templates(topic, mode, persona, language)
        rationale = _pick_text(
            language,
            f"{mode.name} 모드에서 {persona.role} 관점으로 제안됨. 참고 컨텍스트: {context_note}",
            f"Suggested from a {persona.role} perspective in {mode.name} mode. Reference context: {context_note}",
            f"{mode.name} モードで {persona.role} の観点から提案しました。参考コンテキスト: {context_note}",
            f"在{mode.name}模式下从{persona.role}视角给出的建议。参考上下文: {context_note}",
        )
        return [
            Requirement(
                id="",
                title=title,
                description=description,
                category=category,
                priority=priority,
                source_personas=[persona.name],
                rationale=rationale,
            )
            for title, description, category, priority in rows
        ]

    def _mode_templates(self, topic: str, mode: WorkMode, persona: Persona, language: str):
        if mode.key == "brainstorm":
            return [
                (
                    _pick_text(
                        language,
                        f"{persona.name} 아이디어",
                        f"{persona.name} idea",
                        f"{persona.name} アイデア",
                        f"{persona.name} 想法",
                    ),
                    _pick_text(
                        language,
                        f"'{topic}'에 대해 {persona.focus} 관점에서 실험해볼 수 있는 아이디어를 제안한다.",
                        f"Suggest an idea for '{topic}' from the {persona.focus} perspective.",
                        f"'{topic}' について {persona.focus} の観点から試せるアイデアを提案する。",
                        f"从{persona.focus}角度为“{topic}”提出可尝试的想法。",
                    ),
                    Category.FUNCTIONAL,
                    Priority.COULD,
                ),
                (
                    _pick_text(language, "차별화 가능성", "Differentiation potential", "差別化の可能性", "差异化可能性"),
                    _pick_text(
                        language,
                        "기존 방식과 다른 사용자 가치, 자동화 수준, 협업 방식을 탐색한다.",
                        "Explore user value, automation level, and workflow differences from existing tools.",
                        "既存の方法と異なるユーザー価値、自動化レベル、協業方法を探る。",
                        "探索与现有方式不同的用户价值、自动化程度和协作方式。",
                    ),
                    Category.UX,
                    Priority.COULD,
                ),
                (
                    _pick_text(language, "빠른 검증 실험", "Fast validation experiment", "迅速な検証実験", "快速验证实验"),
                    _pick_text(
                        language,
                        "작게 만들어 바로 확인할 수 있는 MVP 실험과 성공 기준을 정의한다.",
                        "Define an MVP experiment and success criteria that can be tested quickly.",
                        "小さく作ってすぐに確認できるMVP実験と成功基準を定義する。",
                        "定义一个可快速验证的MVP实验和成功标准。",
                    ),
                    Category.NON_FUNCTIONAL,
                    Priority.SHOULD,
                ),
            ]
        if mode.key == "risk_review":
            return [
                (
                    _pick_text(language, f"{persona.name} 리스크", f"{persona.name} risk", f"{persona.name} リスク", f"{persona.name} 风险"),
                    _pick_text(
                        language,
                        f"'{topic}'에 대해 {persona.focus} 관점에서 실패 가능성과 영향도를 검토한다.",
                        f"Review failure modes and impact for '{topic}' from the {persona.focus} perspective.",
                        f"'{topic}' について {persona.focus} の観点から失敗可能性と影響度を確認する。",
                        f"从{persona.focus}角度审视“{topic}”的失败可能性和影响。",
                    ),
                    Category.RISK,
                    Priority.MUST,
                ),
                (
                    _pick_text(language, "완화 방안", "Mitigation plan", "緩和策", "缓解方案"),
                    _pick_text(
                        language,
                        "발견된 위험을 낮추기 위한 기술적, 운영적, 정책적 대응을 정의한다.",
                        "Define technical, operational, and policy responses to reduce the identified risk.",
                        "発見されたリスクを下げるための技術的・運用的・方針的な対応を定義する。",
                        "定义用于降低已发现风险的技术、运营和政策应对措施。",
                    ),
                    Category.RISK,
                    Priority.SHOULD,
                ),
                (
                    _pick_text(language, "승인 필요 지점", "Approval gate", "承認が必要な点", "需要审批的点"),
                    _pick_text(
                        language,
                        "보안, 법무, 데이터, 운영 승인 또는 의사결정이 필요한 지점을 식별한다.",
                        "Identify where security, legal, data, or operations approval is required.",
                        "セキュリティ、法務、データ、運用の承認や判断が必要な箇所を特定する。",
                        "识别需要安全、法务、数据或运营审批/决策的环节。",
                    ),
                    Category.INTEGRATION,
                    Priority.SHOULD,
                ),
            ]
        return [
            (
                _pick_text(
                    language,
                    f"{persona.name} 요구사항",
                    f"{persona.name} requirement",
                    f"{persona.name} 要件",
                    f"{persona.name} 需求",
                ),
                _pick_text(
                    language,
                    f"'{topic}'에 대해 {persona.focus} 관점에서 검증 가능한 요구사항 후보를 만든다.",
                    f"Create a verifiable requirement candidate for '{topic}' from the {persona.focus} perspective.",
                    f"'{topic}' について {persona.focus} の観点から検証可能な要件候補を作る。",
                    f"从{persona.focus}角度为“{topic}”创建可验证的需求候选。",
                ),
                Category.FUNCTIONAL,
                Priority.SHOULD,
            ),
            (
                _pick_text(language, "검토 가능한 설명", "Reviewable description", "レビュー可能な説明", "可审查说明"),
                _pick_text(
                    language,
                    "각 후보는 사용자가 채택 또는 제외를 판단할 수 있도록 근거와 기대 효과를 포함한다.",
                    "Each candidate should include rationale and expected effect so the user can accept or reject it.",
                    "各候補には、採用または除外を判断できる根拠と期待効果を含める。",
                    "每个候选项都应包含理由和预期效果，便于用户决定采用或排除。",
                ),
                Category.UX,
                Priority.SHOULD,
            ),
            (
                _pick_text(language, "문서화 기준", "Documentation criteria", "文書化基準", "文档化标准"),
                _pick_text(
                    language,
                    "채택된 항목은 우선순위, 구분, 제안 인격, 근거와 함께 최종 문서에 저장된다.",
                    "Accepted items should be saved in the final document with priority, category, source persona, and rationale.",
                    "採用された項目は、優先度、区分、提案した人格、根拠とともに最終文書へ保存する。",
                    "被采用的条目应连同优先级、类别、建议人格和理由一起保存到最终文档中。",
                ),
                Category.NON_FUNCTIONAL,
                Priority.MUST,
            ),
        ]
