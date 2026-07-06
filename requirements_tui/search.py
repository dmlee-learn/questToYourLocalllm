from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request

from .models import SearchResult


class SearchClient:
    def search(self, topic: str, limit: int = 5) -> list[SearchResult]:
        api_key = os.getenv("SERPAPI_API_KEY")
        if api_key:
            return self._serpapi(topic, api_key, limit)
        return self._fallback(topic, limit)

    def _serpapi(self, topic: str, api_key: str, limit: int) -> list[SearchResult]:
        params = urllib.parse.urlencode(
            {
                "engine": "google",
                "q": f"{topic} software requirements best practices",
                "api_key": api_key,
                "num": limit,
            }
        )
        url = f"https://serpapi.com/search.json?{params}"
        with urllib.request.urlopen(url, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))

        results = []
        for row in payload.get("organic_results", [])[:limit]:
            results.append(
                SearchResult(
                    title=row.get("title", "Untitled"),
                    url=row.get("link", ""),
                    snippet=row.get("snippet", ""),
                )
            )
        return results

    def _fallback(self, topic: str, limit: int) -> list[SearchResult]:
        templates = [
            ("프로젝트 목표와 사용자 문제를 먼저 정의", "기능보다 해결할 사용자 문제와 성공 지표를 먼저 명확히 해야 합니다."),
            ("기능 요구사항과 비기능 요구사항 분리", "성능, 보안, 접근성, 운영 요구사항은 기능 목록과 별도로 추적하는 편이 좋습니다."),
            ("사용자 승인 흐름 포함", "AI가 생성한 요구사항은 최종 사용자가 검토하고 채택 여부를 결정해야 합니다."),
            ("출처와 근거 기록", "검색 결과와 AI 인격별 제안을 문서에 남기면 이후 변경 이유를 추적하기 쉽습니다."),
            ("작은 단위의 요구사항 ID 부여", "각 요구사항에 고유 ID와 우선순위를 붙이면 구현과 테스트로 연결하기 쉽습니다."),
        ]
        return [
            SearchResult(
                title=title,
                url=f"offline://best-practice/{index}",
                snippet=f"{topic}: {snippet}",
            )
            for index, (title, snippet) in enumerate(templates[:limit], start=1)
        ]
