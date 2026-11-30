
import requests

from backend.app.core.config import settings


class LLMServiceError(Exception):
    """Raised when the LLM provider request fails."""


def generate_llm_response(
    messages: list[dict[str, str]],
    temperature: float = 0.2,
    max_tokens: int = 1000,
) -> str:
    """
    Generate a response using the configured OpenRouter model.
    """

    if not messages:
        raise ValueError("Messages must not be empty.")

    if not settings.openrouter_api_key:
        raise LLMServiceError(
            "OpenRouter API key is not configured."
        )

    if not 0 <= temperature <= 2:
        raise ValueError("Temperature must be between 0 and 2.")

    if max_tokens < 1:
        raise ValueError("max_tokens must be positive.")

    url = (
        f"{settings.openrouter_base_url.rstrip('/')}"
        "/chat/completions"
    )

    headers = {
        "Authorization": (
            "Bearer "
            + settings.openrouter_api_key.get_secret_value()
        ),
        "Content-Type": "application/json",
    }

    payload = {
        "model": settings.openrouter_model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=settings.openrouter_timeout,
        )

        response.raise_for_status()

        result = response.json()

        answer = result["choices"][0]["message"]["content"]

        if not isinstance(answer, str) or not answer.strip():
            raise LLMServiceError(
                "The LLM returned an empty response."
            )

        return answer.strip()

    except requests.exceptions.Timeout as exc:
        raise LLMServiceError(
            "The LLM request timed out."
        ) from exc

    except requests.exceptions.RequestException as exc:
        raise LLMServiceError(
            "Unable to communicate with the LLM provider."
        ) from exc

    except (KeyError, IndexError, TypeError, ValueError) as exc:
        if isinstance(exc, LLMServiceError):
            raise

        raise LLMServiceError(
            "The LLM provider returned an invalid response."
        ) from exc
