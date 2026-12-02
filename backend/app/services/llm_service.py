import logging

import requests

from backend.app.core.config import settings

logger = logging.getLogger(__name__)


class LLMServiceError(Exception):
    """Raised when all configured LLM providers fail."""


def _safe_error_summary(response: requests.Response) -> str:
    """Provider error status and message only, truncated.
    Never includes the request body, headers or keys."""
    try:
        err = response.json().get("error", {})
        if isinstance(err, dict):
            status = err.get("status") or err.get("code")
            message = str(err.get("message", ""))[:300]
            return f"{status}: {message}"
    except ValueError:
        pass
    return "non-JSON error body"


def _validate_input(
    messages: list[dict[str, str]],
    temperature: float,
    max_tokens: int,
) -> None:
    if not messages:
        raise ValueError("Messages must not be empty.")

    if not 0 <= temperature <= 2:
        raise ValueError("Temperature must be between 0 and 2.")

    if max_tokens < 1:
        raise ValueError("max_tokens must be positive.")

    for message in messages:
        if (
            not isinstance(message, dict)
            or message.get("role") not in {"system", "user", "assistant"}
            or not isinstance(message.get("content"), str)
        ):
            raise ValueError("Invalid message format.")


def _extract_openrouter_answer(result: dict) -> str:
    choices = result.get("choices")

    if not isinstance(choices, list) or not choices:
        raise LLMServiceError("OpenRouter returned no completion choices.")

    choice = choices[0]
    message = choice.get("message", {})

    if not isinstance(message, dict):
        raise LLMServiceError("OpenRouter returned an invalid message.")

    content = message.get("content")

    if isinstance(content, str):
        answer = content.strip()
    elif isinstance(content, list):
        answer = "\n".join(
            item["text"]
            for item in content
            if isinstance(item, dict)
            and isinstance(item.get("text"), str)
        ).strip()
    else:
        answer = ""

    if not answer:
        logger.warning(
            "OpenRouter returned empty content. finish_reason=%s",
            choice.get("finish_reason"),
        )
        raise LLMServiceError("OpenRouter returned no usable answer.")

    return answer


def _generate_gemini_response(
    messages: list[dict[str, str]],
    temperature: float,
    max_tokens: int,
) -> str:
    if not settings.gemini_api_key:
        raise LLMServiceError("Gemini API key is not configured.")

    system_parts = []
    contents = []

    for message in messages:
        role = message["role"]
        content = message["content"]

        if role == "system":
            system_parts.append(content)
        else:
            contents.append({
                "role": "model" if role == "assistant" else "user",
                "parts": [{"text": content}],
            })

    if not contents:
        raise LLMServiceError("Gemini requires at least one user message.")

    payload = {
        "contents": contents,
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        },
    }

    if system_parts:
        payload["systemInstruction"] = {
            "parts": [{"text": "\n\n".join(system_parts)}]
        }

    url = (
        f"{settings.gemini_base_url.rstrip('/')}/models/"
        f"{settings.gemini_model}:generateContent"
    )

    response = requests.post(
        url,
        headers={
            "x-goog-api-key": settings.gemini_api_key.get_secret_value(),
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=settings.gemini_timeout,
    )

    if not response.ok:
        logger.warning(
            "Gemini request failed. HTTP status: %s. Error: %s",
            response.status_code,
            _safe_error_summary(response),
        )
        response.raise_for_status()

    result = response.json()

    if not isinstance(result, dict):
        raise LLMServiceError("Gemini returned invalid JSON.")

    candidates = result.get("candidates", [])

    if not candidates:
        block_reason = (
            result.get("promptFeedback", {}).get("blockReason")
        )
        raise LLMServiceError(
            f"Gemini returned no candidates. Block reason: {block_reason}"
        )

    candidate = candidates[0]
    parts = candidate.get("content", {}).get("parts", [])

    answer = "\n".join(
        part["text"]
        for part in parts
        if isinstance(part, dict)
        and isinstance(part.get("text"), str)
    ).strip()

    if not answer:
        raise LLMServiceError(
            "Gemini returned no usable text response."
        )

    finish_reason = candidate.get("finishReason")

    if finish_reason == "MAX_TOKENS":
        logger.warning("Gemini response reached the output token limit.")

    logger.info(
        "Gemini generated a response. Model=%s, finish_reason=%s",
        settings.gemini_model,
        finish_reason,
    )

    return answer


def _generate_openrouter_response(
    messages: list[dict[str, str]],
    temperature: float,
    max_tokens: int,
) -> str:
    if not settings.openrouter_api_key:
        raise LLMServiceError("OpenRouter API key is not configured.")

    url = (
        f"{settings.openrouter_base_url.rstrip('/')}"
        "/chat/completions"
    )

    payload = {
        "model": settings.openrouter_model,
        "messages": messages,
        "temperature": temperature,
        "max_completion_tokens": max_tokens,
        "reasoning": {
            "effort": "low",
        },
    }

    response = requests.post(
        url,
        headers={
            "Authorization": (
                "Bearer "
                + settings.openrouter_api_key.get_secret_value()
            ),
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=settings.openrouter_timeout,
    )

    if not response.ok:
        logger.warning(
            "OpenRouter request failed. HTTP status: %s. Error: %s",
            response.status_code,
            _safe_error_summary(response),
        )
        response.raise_for_status()

    result = response.json()

    if not isinstance(result, dict):
        raise LLMServiceError("OpenRouter returned invalid JSON.")

    if result.get("error"):
        raise LLMServiceError("OpenRouter reported an API error.")

    answer = _extract_openrouter_answer(result)

    logger.info(
        "OpenRouter generated a response. Model=%s, provider=%s",
        result.get("model"),
        result.get("provider"),
    )

    return answer


def generate_llm_response(
    messages: list[dict[str, str]],
    temperature: float = 0.2,
    max_tokens: int = 3000,
) -> str:
    """
    Generate an answer using Gemini first and OpenRouter as fallback.
    """

    _validate_input(messages, temperature, max_tokens)

    providers = [
        ("Gemini", _generate_gemini_response),
        ("OpenRouter", _generate_openrouter_response),
    ]

    failures = []

    for provider_name, provider_function in providers:
        try:
            logger.info("Attempting LLM provider: %s", provider_name)

            answer = provider_function(
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )

            logger.info(
                "LLM response successfully generated using %s.",
                provider_name,
            )

            return answer

        except (
            requests.exceptions.RequestException,
            ValueError,
            LLMServiceError,
        ) as exc:
            logger.warning(
                "%s provider failed: %s",
                provider_name,
                type(exc).__name__,
            )
            failures.append(provider_name)

    raise LLMServiceError(
        "All configured LLM providers failed: "
        + ", ".join(failures)
    )