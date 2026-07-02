import json
import logging
import os
from typing import Any

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("skillmentor.llm")


class LLMClient:
    """Small OpenAI-compatible JSON client with a deterministic mock fallback."""

    def __init__(self) -> None:
        self.api_key = os.getenv("LLM_API_KEY", "").strip()
        self.base_url = os.getenv("LLM_BASE_URL", "https://openrouter.ai/api/v1").strip()
        self.model = os.getenv("LLM_MODEL", "openrouter/free").strip()
        self.mock_mode = not bool(self.api_key)
        self._client = None
        if not self.mock_mode:
            from openai import OpenAI

            self._client = OpenAI(api_key=self.api_key, base_url=self.base_url)
        logger.info(
            "LLM initialized: mode=%s model=%s base_url=%s",
            "mock" if self.mock_mode else "live",
            self.model,
            self.base_url,
        )

    def json_response(
        self,
        *,
        task: str,
        context: dict[str, Any],
        fallback: dict[str, Any],
    ) -> dict[str, Any]:
        if self.mock_mode:
            logger.info("LLM mock response: task=%s", task)
            return fallback

        try:
            response = self._client.chat.completions.create(
                model=self.model,
                temperature=0.2,
                response_format={"type": "json_object"},
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are SkillMentor, an autonomous learning coach. "
                            "Return only valid JSON. Keep content concise, safe, and practical."
                        ),
                    },
                    {
                        "role": "user",
                        "content": json.dumps(
                            {"task": task, "context": context, "required_shape": fallback},
                            ensure_ascii=False,
                        ),
                    },
                ],
            )
            content = response.choices[0].message.content or "{}"
            generated = json.loads(content)
            if not isinstance(generated, dict):
                raise ValueError("LLM response was not a JSON object")
            return {**fallback, **generated}
        except Exception as exc:
            logger.warning("LLM task failed; using deterministic fallback: task=%s error=%s", task, exc)
            return fallback


llm_client = LLMClient()

