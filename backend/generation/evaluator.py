"""
Faithfulness Evaluator — Post-generation hallucination detection.

Checks whether the generated answer is grounded in the retrieved context.
Uses the LLM itself to evaluate claim-by-claim whether each statement 
is supported by the source material.
"""
import json
import logging
from typing import Dict, Optional

import httpx

from backend.config import OLLAMA_HOST, LLM_MODEL

logger = logging.getLogger(__name__)

FAITHFULNESS_PROMPT = """You are a precise fact-checking assistant. Your job is to evaluate whether an AI-generated answer is faithfully grounded in the provided source context.

CONTEXT (source material):
{context}

ANSWER (to evaluate):
{answer}

INSTRUCTIONS:
1. Break the answer into individual claims/statements.
2. For each claim, check if it is supported by the context.
3. Return a JSON object with:
   - "score": a float from 0.0 to 1.0 (fraction of claims supported)
   - "total_claims": number of claims found
   - "supported_claims": number of claims supported by context
   - "verdict": "faithful" if score >= 0.7, "partial" if >= 0.4, "hallucinated" if < 0.4
   - "unsupported": list of claims NOT found in context (max 3)

Return ONLY valid JSON, no other text."""


async def check_faithfulness(
    answer: str,
    context: str,
    model: str = None,
) -> Optional[Dict]:
    """
    Evaluate whether the generated answer is grounded in the retrieved context.
    
    Returns:
        Dict with faithfulness score, verdict, and unsupported claims.
        None if evaluation fails.
    """
    if not answer or not context or len(answer.strip()) < 10:
        return None

    model = model or LLM_MODEL
    prompt = FAITHFULNESS_PROMPT.format(
        context=context[:3000],  # Limit context to avoid token overflow
        answer=answer[:1500],
    )

    url = f"{OLLAMA_HOST}/api/chat"
    payload = {
        "model": model,
        "messages": [
            {"role": "user", "content": prompt},
        ],
        "stream": False,
        "think": False,
        "options": {
            "temperature": 0.0,
            "num_predict": 300,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            raw = resp.json().get("message", {}).get("content", "").strip()

            # Try to extract JSON from the response
            # Handle cases where LLM wraps JSON in markdown code blocks
            if "```" in raw:
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
                raw = raw.strip()

            result = json.loads(raw)
            
            # Validate expected fields
            score = float(result.get("score", 0))
            if score < 0 or score > 1:
                score = max(0.0, min(1.0, score))
            
            return {
                "score": round(score, 2),
                "total_claims": int(result.get("total_claims", 0)),
                "supported_claims": int(result.get("supported_claims", 0)),
                "verdict": result.get("verdict", "unknown"),
                "unsupported": result.get("unsupported", [])[:3],
            }

    except json.JSONDecodeError:
        logger.warning(f"Faithfulness check returned non-JSON: {raw[:200]}")
        return None
    except Exception as e:
        logger.warning(f"Faithfulness check failed: {e}")
        return None


RELEVANCY_PROMPT = """You are evaluating whether an AI answer is relevant to the user's question.

Question: {question}
Answer: {answer}

Rate the answer's relevancy on a scale of 0.0 to 1.0:
- 1.0: Directly and completely answers the question
- 0.7: Mostly answers the question with minor gaps
- 0.4: Partially relevant but misses key parts
- 0.1: Barely related to the question
- 0.0: Completely irrelevant

Return ONLY a JSON object: {{"score": <float>, "reason": "<brief explanation>"}}"""


async def check_relevancy(
    question: str,
    answer: str,
    model: str = None,
) -> Optional[Dict]:
    """
    Evaluate whether the answer is relevant to the question asked.
    """
    if not answer or not question:
        return None

    model = model or LLM_MODEL
    prompt = RELEVANCY_PROMPT.format(question=question, answer=answer[:1000])

    url = f"{OLLAMA_HOST}/api/chat"
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "think": False,
        "options": {"temperature": 0.0, "num_predict": 150},
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            raw = resp.json().get("message", {}).get("content", "").strip()
            if "```" in raw:
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
                raw = raw.strip()
            result = json.loads(raw)
            return {
                "score": round(max(0.0, min(1.0, float(result.get("score", 0)))), 2),
                "reason": result.get("reason", ""),
            }
    except Exception as e:
        logger.warning(f"Relevancy check failed: {e}")
        return None
