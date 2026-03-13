# app/router.py

import json
import os
from datetime import datetime
from typing import Dict, Any

from openai import OpenAI  # pip install openai

from .prompts import EXPERT_PROMPTS

# Create OpenAI client using env var OPENAI_API_KEY
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

ROUTE_LOG_PATH = os.getenv("ROUTE_LOG_PATH", "route_log.jsonl")

INTENT_LABELS = ["code", "data", "writing", "career", "unclear"]

CLASSIFIER_SYSTEM_PROMPT = (
    "Your task is to classify the user's intent. "
    "Based on the user message below, choose one of the following labels: "
    "code, data, writing, career, unclear. "
    "Respond with a single JSON object containing two keys: "
    "'intent' (the label you chose) and 'confidence' (a float from 0.0 to 1.0, "
    "representing your certainty). "
    "Do not provide any other text or explanation."
)

CONFIDENCE_THRESHOLD = 0.7  # if below, we treat as unclear


def _safe_parse_classifier_response(text: str) -> Dict[str, Any]:
    """
    Try to parse the classifier LLM response as JSON.
    On any error, return default unclear intent.
    """
    try:
        data = json.loads(text)
        intent = data.get("intent", "unclear")
        confidence = float(data.get("confidence", 0.0))
        if intent not in INTENT_LABELS:
            intent = "unclear"
        # clamp confidence into [0, 1]
        confidence = max(0.0, min(1.0, confidence))
        return {"intent": intent, "confidence": confidence}
    except Exception:
        # Malformed or non‑JSON – default as required
        return {"intent": "unclear", "confidence": 0.0}


def classify_intent(message: str) -> Dict[str, Any]:
    """
    Call a small LLM to classify the intent of the message.
    Returns: { "intent": str, "confidence": float }
    """
    # Manual override: message can start with @code, @data, @writing, @career
    lowered = message.strip().lower()
    for label in INTENT_LABELS:
        if label != "unclear" and lowered.startswith(f"@{label}"):
            # Strip the prefix from the real message before returning
            cleaned_message = message[len(label) + 2 :].lstrip()
            return {
                "intent": label,
                "confidence": 1.0,
                "cleaned_message": cleaned_message,
            }

    # Normal automatic classification
    completion = client.chat.completions.create(
        model="gpt-4.1-mini",
        messages=[
            {"role": "system", "content": CLASSIFIER_SYSTEM_PROMPT},
            {"role": "user", "content": message},
        ],
        temperature=0.0,
        max_tokens=50,
    )

    raw_text = completion.choices[0].message.content.strip()
    parsed = _safe_parse_classifier_response(raw_text)

    # include original message so caller can use it
    parsed["cleaned_message"] = message
    return parsed


def _generate_with_persona(persona_key: str, message: str) -> str:
    """
    Call the main LLM with a chosen expert system prompt.
    """
    system_prompt = EXPERT_PROMPTS[persona_key]
    completion = client.chat.completions.create(
        model="gpt-4.1",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": message},
        ],
        temperature=0.4,
        max_tokens=800,
    )
    return completion.choices[0].message.content.strip()


def _build_clarifying_question(message: str) -> str:
    return (
        "I'm not completely sure what kind of help you want. "
        "Are you mainly asking for help with coding, data analysis, writing, "
        "or career advice? Please explain in one or two sentences."
    )


def _log_route(
    intent: str,
    confidence: float,
    user_message: str,
    final_response: str,
) -> None:
    """
    Append a JSON object on one line into route_log.jsonl.
    """
    log_entry = {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "intent": intent,
        "confidence": confidence,
        "user_message": user_message,
        "final_response": final_response,
    }
    with open(ROUTE_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(log_entry) + "\n")


def route_and_respond(user_message: str) -> str:
    """
    Main function: classify, route to persona, ask clarifying if unclear,
    and log everything. Returns the final response string.
    """
    classification = classify_intent(user_message)
    intent = classification["intent"]
    confidence = float(classification["confidence"])
    cleaned_message = classification.get("cleaned_message", user_message)

    # Apply confidence threshold
    if confidence < CONFIDENCE_THRESHOLD and intent != "unclear":
        intent = "unclear"

    if intent == "unclear":
        final_response = _build_clarifying_question(cleaned_message)
    else:
        final_response = _generate_with_persona(intent, cleaned_message)

    _log_route(intent, confidence, user_message, final_response)
    return final_response
