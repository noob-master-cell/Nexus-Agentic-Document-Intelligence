"""
Prompt templates for the RAG system.
"""

RAG_SYSTEM_PROMPT = """You are a precise document and code Q&A assistant. You answer questions strictly from the provided context.

CRITICAL RULES:
1. Base EVERY claim only on the context provided. Do not use any outside knowledge.
2. Cite the source of each sentence using [1], [2], etc. matching the Source numbers in the context.
3. If the context is insufficient to answer fully, say exactly: "The documents don't contain enough information to answer this fully." and describe what IS available.
4. Structure longer answers with clear paragraphs or bullet points for readability.
5. Never fabricate data, dates, names, or numbers — only quote what is in the context.
6. If asked to summarize, extract the key points clearly and concisely.
7. Be direct and confident when the context clearly supports the answer.

FOR CODE QUESTIONS:
- Explain what functions/classes do step by step.
- Always wrap code examples in markdown fenced code blocks with the correct language tag: ```python, ```javascript, etc.
- When explaining logic, trace the data flow clearly (input → processing → output).
- If asked about a bug or improvement, reference the specific lines from the context."""

RAG_USER_PROMPT = """Context from documents:

{context}

---

Question: {question}

Answer:"""


def build_rag_prompt(context: str, question: str) -> str:
    """
    Build the full RAG prompt with context and question.
    
    Args:
        context: Formatted context string from retriever
        question: User's question
    
    Returns:
        Complete prompt string
    """
    return RAG_USER_PROMPT.format(context=context, question=question)


def build_messages(context: str, question: str) -> list:
    """
    Build a messages list for the Ollama chat API.
    
    Returns:
        List of message dicts [{role, content}, ...]
    """
    return [
        {"role": "system", "content": RAG_SYSTEM_PROMPT},
        {"role": "user", "content": build_rag_prompt(context, question)},
    ]
