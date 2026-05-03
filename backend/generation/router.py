import json
import logging
import re
from typing import List, Dict
import httpx

from backend.config import OLLAMA_HOST, LLM_MODEL

logger = logging.getLogger(__name__)

ROUTER_PROMPT = """You are an intelligent query routing agent. Your job is to analyze the user's question and determine the best tool to answer it.

Available Tools:
1. "vector_db": Use this if the user is asking about specific documents they uploaded, specific files, codebases, or proprietary information.
2. "direct_answer": Use this if the user is just saying hello, asking a general knowledge question (like "what is python?"), or asking you to write code from scratch.
3. "web_search": Use this if the user is asking about real-time events, current weather, news, today's stock prices, or anything that requires checking the live internet.

Analyze the question and output ONLY a raw JSON object (no markdown, no backticks, no extra text) with the following format:
{"tool": "vector_db", "reason": "User is asking about a specific PDF document."}
OR
{"tool": "direct_answer", "reason": "User is just saying hello."}
OR
{"tool": "web_search", "reason": "User is asking for the current price of Bitcoin."}

User Question: {question}"""

async def route_query(question: str, history: List[Dict[str, str]] = None) -> str:
    """
    Decide whether to search the vector DB or just answer directly.
    Returns "vector_db" or "direct_answer".
    """
    # Expanded quick heuristics
    lower_q = question.lower().strip()
    
    if lower_q.startswith("/web "):
        return "web_search"
        
    clean_q = re.sub(r'[^a-z\s]', '', lower_q)
    if clean_q in ("hi", "hello", "hey", "how are you", "who are you", "hi how are you"):
        return "direct_answer"
        
    web_keywords = ["weather", "price of", "who won", "current", "latest news", "today"]
    if any(kw in lower_q for kw in web_keywords):
        return "web_search"

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{OLLAMA_HOST}/api/generate",
                json={
                    "model": LLM_MODEL, 
                    "prompt": ROUTER_PROMPT.format(question=question),
                    "stream": False,
                    "format": "json",
                    "options": {"temperature": 0.0, "num_predict": 100}
                },
                timeout=10.0,
            )
            response.raise_for_status()
            
            text = response.json().get("response", "").strip()
            
            # Robust parsing (in case model wraps in markdown anyway)
            match = re.search(r'"tool"\s*:\s*"([^"]+)"', text)
            if match:
                tool = match.group(1)
            else:
                tool = "vector_db"
                
            if tool not in ["vector_db", "direct_answer", "web_search"]:
                tool = "vector_db"
                
            logger.info(f"Query Router chose {tool} for '{question}'")
            return tool

    except Exception as e:
        logger.error(f"Routing failed, defaulting to vector_db: {e}")
        return "vector_db"
