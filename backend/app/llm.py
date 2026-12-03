"""Local LLM client for summarizing meetings via a llama.cpp server.

Talks directly to llama.cpp (HTTP POST /completion) with a GGUF model file
running on CPU. No Ollama.

Supported languages: Arabic ("ar", Fusha) and French ("fr"); Darija is
best-effort and falls back to the French prompt.
"""

import json
from typing import Any

import httpx
from pydantic import ValidationError

from app.config import SETTINGS
from app.models import Summary

LLAMA_COMPLETION_PATH = "/completion"

# Temperature fixed per the task spec.
LLAMA_TEMPERATURE = 0.3
# Max tokens generated for the summary.
LLAMA_N_PREDICT = 512
# Stop sequences discouraging the model from rambling past the JSON object.
LLAMA_STOP = ["\n\n", "```"]


def _build_prompt(transcript: str, language: str) -> str:
    """Return a language-matched prompt instructing the model to emit strict JSON.

    The model must output *only* a JSON object with the keys ``goal``,
    ``action_items``, ``decisions`` and ``key_points`` and no extra text.
    """
    if language == "ar":
        return (
            "أنت مساعد متخصص في تلخيص الاجتماعات، أجب بالعربية الفصحى فقط.\n"
            "اقرأ نص الاجتماع أدناه واستخرج منه خلاصة منظمة بصيغة JSON صارم فقط، "
            "دون أي نص إضافي قبل أو بعد كائن JSON.\n"
            "المفاتيح المطلوبة في كائن JSON:\n"
            '- "goal": هدف الاجتماع (نص).\n'
            '- "action_items": قائمة المهام، كل عنصر كائن يحوي "id" و "task" و "owner" (اختياري) و "due" (اختياري) و "status".\n'
            '- "decisions": قائمة القرارات التي تم اتخاذها (نصوص).\n'
            '- "key_points": قائمة النقاط الأساسية (نصوص).\n'
            "نص الاجتماع:\n"
            f"{transcript}\n"
        )

    # French (default for "fr"; Darija best-effort falls back to this prompt).
    return (
        "Vous êtes un assistant spécialisé dans le résumé de réunions. "
        "Répondez en français uniquement.\n"
        "Lisez la transcription de la réunion ci-dessous et extrayez un résumé "
        "structuré au format JSON strict uniquement, sans aucun texte avant ou "
        "après l'objet JSON.\n"
        "Clés requises dans l'objet JSON :\n"
        '- "goal" : objectif de la réunion (texte).\n'
        '- "action_items" : liste de tâches, chaque élément est un objet contenant "id", "task", "owner" (optionnel), "due" (optionnel) et "status".\n'
        '- "decisions" : liste des décisions prises (textes).\n'
        '- "key_points" : liste des points clés (textes).\n'
        "Transcription :\n"
        f"{transcript}\n"
    )


def summarize_meeting(transcript: str, language: str) -> Summary:
    """Summarize a meeting transcript via the llama.cpp server.

    Sends ``POST {LLAMA_BASE_URL}/completion`` with a JSON payload
    (model, prompt, n_predict, temperature, stop), parses the completion
    content as JSON and returns a :class:`Summary` Pydantic model.

    Args:
        transcript: The meeting transcript text.
        language: "ar" for Arabic (Fusha) or "fr" for French.

    Returns:
        A :class:`Summary` populated from the model's JSON output.

    Raises:
        RuntimeError: if the llama.cpp server cannot be reached, with message
            ``"llama.cpp server not reachable at {url}"``.
        ValueError: if the server returns missing or invalid JSON.
    """
    url = f"{SETTINGS.LLAMA_BASE_URL}{LLAMA_COMPLETION_PATH}"
    prompt = _build_prompt(transcript, language)
    payload: dict[str, Any] = {
        "model": SETTINGS.LLAMA_MODEL_PATH,
        "prompt": prompt,
        "n_predict": LLAMA_N_PREDICT,
        "temperature": LLAMA_TEMPERATURE,
        "stop": LLAMA_STOP,
    }

    try:
        response = httpx.post(url, json=payload, timeout=30.0)
    except httpx.RequestError as exc:
        raise RuntimeError(f"llama.cpp server not reachable at {url}") from exc

    try:
        body = response.json()
    except ValueError as exc:
        raise ValueError(f"llama.cpp at {url} returned invalid JSON: {exc}") from exc

    if not isinstance(body, dict):
        raise ValueError(f"llama.cpp at {url} returned unexpected response body")
    content = body.get("content")
    if not isinstance(content, str) or not content.strip():
        raise ValueError(f"llama.cpp at {url} returned no completion content")

    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ValueError(f"llama.cpp completion at {url} is not valid JSON: {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError(f"llama.cpp completion at {url} is not a JSON object")

    # The client requested the language, so the summary language is guaranteed
    # by the client rather than trusted to the model output.
    data["language"] = language

    try:
        return Summary(**data)
    except ValidationError as exc:
        raise ValueError(
            f"llama.cpp completion at {url} does not match Summary schema: {exc}"
        ) from exc
