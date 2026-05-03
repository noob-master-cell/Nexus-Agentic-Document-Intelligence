"""
LLM wrapper for streaming generation via Ollama.
Uses httpx for async streaming to the Ollama API.
"""
import json
import logging
from typing import AsyncGenerator, List, Dict, Optional

import httpx

from backend.config import OLLAMA_HOST, LLM_MODEL, OPENAI_API_KEY, OPENAI_API_BASE
from backend.generation.prompts import build_rag_prompt, RAG_SYSTEM_PROMPT

logger = logging.getLogger(__name__)


async def rewrite_query(question: str, history: List[Dict[str, str]], model: str = None) -> str:
    """
    Given a chat history and a follow-up question, rewrite the question into a 
    standalone query that can be used for vector search.
    """
    model = model or LLM_MODEL
    
    # We only need the last few turns for context
    recent_history = history[-4:]
    history_text = "\n".join([
        f"{'User' if m['role'] == 'user' else 'Assistant'}: {m['text']}" 
        for m in recent_history
    ])
    
    sys_prompt = (
        "You are a search query rewriting assistant. "
        "Given the conversation history and a new follow-up question, "
        "rewrite the follow-up question into a standalone, detailed query that captures all necessary context. "
        "If the question is already standalone or changes the topic, return it unchanged. "
        "Output ONLY the rewritten query, nothing else."
    )
    user_prompt = f"Chat History:\n{history_text}\n\nFollow-up question: {question}\n\nRewritten standalone query:"

    if OPENAI_API_KEY:
        url = f"{OPENAI_API_BASE}/chat/completions"
        headers = {
            "Authorization": f"Bearer {OPENAI_API_KEY}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "temperature": 0.1,
            "top_p": 0.9,
        }
    else:
        url = f"{OLLAMA_HOST}/api/chat"
        headers = {}
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "think": False,
            "options": {
                "temperature": 0.1,
                "top_p": 0.9,
                "num_predict": 100,
            },
        }
    
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            if OPENAI_API_KEY:
                rewritten = data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
            else:
                rewritten = data.get("message", {}).get("content", "").strip()
            # Fallback if empty or something weird
            if not rewritten or len(rewritten) < 3:
                return question
            return rewritten
    except Exception as e:
        logger.warning(f"Query rewriting failed: {e}. Using original question.")
        return question


async def generate_hyde_document(question: str, model: str = None) -> str:
    """
    HyDE (Hypothetical Document Embeddings):
    Generates a fake, hypothetical answer to the user's question.
    Embedding this fake answer (which contains expected keywords and jargon)
    yields significantly higher retrieval accuracy than embedding the short question itself.
    """
    model = model or LLM_MODEL
    
    prompt = (
        "Please write a short, factual, and detailed paragraph answering the following question. "
        "Do not use filler words like 'Here is the answer'. Just write the paragraph as if it were extracted from a textbook or technical document.\n\n"
        f"Question: {question}"
    )

    if OPENAI_API_KEY:
        url = f"{OPENAI_API_BASE}/chat/completions"
        headers = {
            "Authorization": f"Bearer {OPENAI_API_KEY}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "temperature": 0.2,
        }
    else:
        url = f"{OLLAMA_HOST}/api/generate"
        headers = {}
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "think": False,
            "options": {
                "temperature": 0.2,
                "num_predict": 150,
            }
        }
    
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            if OPENAI_API_KEY:
                hypothetical_answer = resp.json().get("choices", [{}])[0].get("message", {}).get("content", "").strip()
            else:
                hypothetical_answer = resp.json().get("response", "").strip()
            # We return the combination of the original query + the hypothetical answer
            # to ensure both exact keyword match and semantic density.
            return f"{question}\n{hypothetical_answer}"
    except Exception as e:
        logger.warning(f"HyDE generation failed: {e}")
        return question


async def stream_generate(
    question: str,
    context: str,
    history: Optional[List[Dict[str, str]]] = None,
    model: str = None,
    system_prompt: str = None,
    user_prompt: str = None,
) -> AsyncGenerator[str, None]:
    """
    Stream tokens from Ollama for a RAG query.
    
    Uses the /api/chat endpoint with system + user messages.
    Yields individual tokens as they arrive.
    
    Args:
        question: User's question
        context: Formatted context from retriever
        model: Override model name (defaults to config)
    
    Yields:
        Individual tokens (strings)
    """
    model = model or LLM_MODEL
    url = f"{OLLAMA_HOST}/api/chat"

    messages = [{"role": "system", "content": system_prompt or RAG_SYSTEM_PROMPT}]
    
    # Insert history if available (last 6 turns for better context)
    if history:
        for msg in history[-6:]:
            messages.append({
                "role": msg["role"], 
                "content": msg["text"]
            })
            
    # Add the final user prompt with context
    messages.append({
        "role": "user",
        "content": user_prompt or build_rag_prompt(context, question),
    })

    if OPENAI_API_KEY:
        url = f"{OPENAI_API_BASE}/chat/completions"
        headers = {
            "Authorization": f"Bearer {OPENAI_API_KEY}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": model,
            "messages": messages,
            "stream": True,
            "temperature": 0.1,
            "top_p": 0.85,
        }
    else:
        url = f"{OLLAMA_HOST}/api/chat"
        headers = {}
        payload = {
            "model": model,
            "messages": messages,
            "stream": True,
            "think": False,
            "options": {
                "temperature": 0.1,      # Very low = highly factual, grounded
                "top_p": 0.85,           # Slightly constrained nucleus for precision
                "top_k": 40,             # Limit vocabulary choices
                "repeat_penalty": 1.1,   # Discourage repetitive phrasing
                "num_predict": 2048,     # Allow longer, more complete answers
            },
        }

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream("POST", url, headers=headers, json=payload) as response:
                response.raise_for_status()
                
                think_buffer = ""
                in_think_block = False
                
                async for line in response.aiter_lines():
                    if not line:
                        continue
                        
                    # Handle OpenAI format
                    if OPENAI_API_KEY:
                        if line.startswith("data: "):
                            if line.strip() == "data: [DONE]":
                                break
                            try:
                                data = json.loads(line[6:])
                                choices = data.get("choices", [])
                                if choices and "delta" in choices[0]:
                                    token = choices[0]["delta"].get("content", "")
                                    if token:
                                        yield token
                            except json.JSONDecodeError:
                                pass
                        continue

                    # Handle Ollama format
                    try:
                        data = json.loads(line)
                        if "message" in data and "content" in data["message"]:
                            token = data["message"]["content"]
                            if token:
                                think_buffer += token
                                
                                # Consume and discard <think> blocks
                                while True:
                                    if in_think_block:
                                        end_idx = think_buffer.find("</think>")
                                        if end_idx != -1:
                                            think_buffer = think_buffer[end_idx + len("</think>"):]
                                            in_think_block = False
                                        else:
                                            think_buffer = ""
                                            break
                                    else:
                                        start_idx = think_buffer.find("<think>")
                                        if start_idx != -1:
                                            clean = think_buffer[:start_idx]
                                            if clean:
                                                yield clean
                                            think_buffer = think_buffer[start_idx + len("<think>"):]
                                            in_think_block = True
                                        else:
                                            safe_len = max(0, len(think_buffer) - 8)
                                            if safe_len > 0:
                                                yield think_buffer[:safe_len]
                                                think_buffer = think_buffer[safe_len:]
                                            break

                        # Check if generation is complete
                        if data.get("done", False):
                            if think_buffer and not in_think_block:
                                yield think_buffer
                            return
                    except json.JSONDecodeError:
                        continue
    except httpx.TimeoutException:
        yield "\n\n[Error: Response timed out. Please try again.]"
    except httpx.ConnectError:
        yield "\n\n[Error: Cannot connect to Ollama. Make sure it's running.]"
    except Exception as e:
        logger.error(f"LLM streaming error: {e}")
        yield f"\n\n[Error: {str(e)}]"


async def generate_sync(
    question: str,
    context: str,
    history: Optional[List[Dict[str, str]]] = None,
    model: str = None,
) -> str:
    """
    Non-streaming generation for benchmarks.
    Collects all tokens and returns the full response.
    """
    model = model or LLM_MODEL
    full_response = []

    async for token in stream_generate(question, context, history, model):
        full_response.append(token)

    return "".join(full_response)
