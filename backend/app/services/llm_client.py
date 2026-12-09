import json
import re
from typing import Any, Optional
import httpx

from app.config import get_settings


def _extract_json_from_text(raw: str) -> dict[str, Any]:
    """Robustly parse JSON even if the model wrapped it in markdown fences."""
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            return json.loads(cleaned[start : end + 1])
        raise


def _extract_gemini_text(data: dict[str, Any]) -> str:
    """Extract the final non-thought text part from Gemini generateContent responses."""
    parts = data["candidates"][0]["content"]["parts"]
    text_parts = [p["text"] for p in parts if isinstance(p, dict) and "text" in p and not p.get("thought")]
    if not text_parts:
        text_parts = [p["text"] for p in parts if isinstance(p, dict) and "text" in p]
    return "\n".join(text_parts)


class LLMClient:
    """Unified async LLM client supporting Gemini (text + vision), OpenAI, and deterministic local fallback."""

    def __init__(self) -> None:
        self.last_error: str = ""
        self.last_source: str = "mock"

    def _gemini_url(self, api_key: str, model: str) -> str:
        if api_key.startswith("AQ."):
            return f"https://aiplatform.googleapis.com/v1/publishers/google/models/{model}:generateContent?key={api_key}"
        return f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

    def _safe_err(self, exc: Exception) -> str:
        msg = re.sub(r"key=[^&\s'\"]+", "key=***", str(exc))
        return f"{type(exc).__name__}: {msg[:180]}"

    async def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.35,
    ) -> Optional[dict[str, Any]]:
        """Attempt live LLM JSON completion if API key is configured; return None in mock mode or on error."""
        settings = get_settings()
        mode = settings.llm_mode
        if mode == "mock":
            self.last_source = "mock"
            self.last_error = ""
            return None

        try:
            if mode == "gemini":
                res = await self._call_gemini(
                    api_key=settings.gemini_api_key,
                    model=settings.gemini_model,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    temperature=temperature,
                )
                self.last_source = "gemini"
                self.last_error = ""
                return res
            if mode == "openai":
                res = await self._call_openai(
                    api_key=settings.openai_api_key,
                    model=settings.openai_model,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    temperature=temperature,
                )
                self.last_source = "openai"
                self.last_error = ""
                return res
        except Exception as exc:
            self.last_source = "fallback"
            self.last_error = self._safe_err(exc)
            return None
        return None

    async def complete_vision_json(
        self,
        system_prompt: str,
        user_prompt: str,
        image_base64: str,
        mime_type: str = "image/jpeg",
    ) -> Optional[dict[str, Any]]:
        """Analyze an image frame using Gemini Multimodal or OpenAI Vision when API key is configured."""
        settings = get_settings()
        mode = settings.llm_mode
        if mode == "mock":
            return None

        try:
            if mode == "gemini":
                url = self._gemini_url(settings.gemini_api_key, settings.gemini_model)
                payload = {
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": [
                        {
                            "role": "user",
                            "parts": [
                                {"text": user_prompt},
                                {"inlineData": {"mimeType": mime_type, "data": image_base64}},
                            ],
                        }
                    ],
                    "generationConfig": {
                        "temperature": 0.1,
                        "responseMimeType": "application/json",
                    },
                }
                async with httpx.AsyncClient(timeout=25.0) as client:
                    resp = await client.post(url, json=payload)
                    resp.raise_for_status()
                    data = resp.json()
                    return _extract_json_from_text(_extract_gemini_text(data))

            if mode == "openai":
                url = "https://api.openai.com/v1/chat/completions"
                headers = {"Authorization": f"Bearer {settings.openai_api_key}", "Content-Type": "application/json"}
                payload = {
                    "model": settings.openai_model,
                    "temperature": 0.1,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": user_prompt},
                                {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{image_base64}"}},
                            ],
                        },
                    ],
                }
                async with httpx.AsyncClient(timeout=25.0) as client:
                    resp = await client.post(url, headers=headers, json=payload)
                    resp.raise_for_status()
                    data = resp.json()
                    return _extract_json_from_text(data["choices"][0]["message"]["content"])
        except Exception as exc:
            self.last_error = self._safe_err(exc)
            return None
        return None

    async def _call_gemini(
        self,
        api_key: str,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
    ) -> Optional[dict[str, Any]]:
        url = self._gemini_url(api_key, model)
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "responseMimeType": "application/json",
            },
        }
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return _extract_json_from_text(_extract_gemini_text(data))

    async def _call_openai(
        self,
        api_key: str,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
    ) -> Optional[dict[str, Any]]:
        url = "https://api.openai.com/v1/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        payload = {
            "model": model,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return _extract_json_from_text(data["choices"][0]["message"]["content"])


llm_client = LLMClient()
