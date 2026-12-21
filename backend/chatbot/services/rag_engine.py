"""
RAG-based conversational query interface over a user's financial data.

Each transaction/budget is turned into a short natural-language "document".
When OPENAI_API_KEY is set, we embed those documents with OpenAIEmbeddings,
build an in-memory FAISS index per-request, retrieve the most relevant
documents for the user's question, and ask a ChatOpenAI model to answer
grounded in that retrieved context (classic RAG).

When no API key is configured, we fall back to a deterministic analytics
responder (pandas aggregations over the same data) so the chat endpoint still
works without any external dependency.
"""
import logging
from django.conf import settings
from django.db.models import Sum

from transactions.models import Transaction
from budgets.models import Budget

logger = logging.getLogger(__name__)


def _transactions_to_documents(user) -> list[str]:
    docs = []
    qs = Transaction.objects.filter(user=user).order_by("-date")[:500]
    for t in qs:
        docs.append(
            f"On {t.date}, a transaction of {t.amount} was made at '{t.merchant}' "
            f"in category '{t.get_category_display()}'. Description: {t.description or 'N/A'}. "
            f"Flagged as anomaly: {t.is_anomaly}."
        )
    for b in Budget.objects.filter(user=user):
        docs.append(f"Budget: the monthly limit for category '{b.get_category_display()}' is {b.monthly_limit}.")
    return docs


def _fallback_analytics_answer(user, question: str) -> str:
    """Simple deterministic answer using aggregate stats, used when no LLM is available."""
    q = question.lower()
    qs = Transaction.objects.filter(user=user)

    if "anomal" in q or "unusual" in q:
        count = qs.filter(is_anomaly=True).count()
        latest = qs.filter(is_anomaly=True).order_by("-date")[:3]
        details = "; ".join(f"{t.merchant} ({t.amount}) on {t.date}" for t in latest)
        return f"You have {count} flagged anomalous transaction(s). Most recent: {details or 'none'}."

    if "spend" in q or "spent" in q or "expense" in q:
        total = qs.filter(amount__lt=0).aggregate(total=Sum("amount"))["total"] or 0
        return f"Your total recorded expenses are {abs(float(total)):.2f} across {qs.filter(amount__lt=0).count()} transactions."

    if "income" in q or "salary" in q or "earn" in q:
        total = qs.filter(amount__gt=0).aggregate(total=Sum("amount"))["total"] or 0
        return f"Your total recorded income is {float(total):.2f}."

    if "budget" in q:
        budgets = Budget.objects.filter(user=user)
        if not budgets.exists():
            return "You haven't set up any budgets yet. Add one from the Budgets page."
        lines = [f"{b.get_category_display()}: limit {b.monthly_limit}" for b in budgets]
        return "Your current budgets: " + "; ".join(lines)

    return (
        "I can answer questions about your spending, income, budgets, and anomalies once "
        "OPENAI_API_KEY is configured for richer natural-language answers. Try asking things "
        "like 'How much did I spend on dining this month?' or 'Show me my recent anomalies.'"
    )


def _get_llm_and_embeddings():
    if not settings.OPENAI_API_KEY:
        return None, None
    try:
        from langchain_openai import ChatOpenAI, OpenAIEmbeddings

        llm = ChatOpenAI(model=settings.OPENAI_MODEL, api_key=settings.OPENAI_API_KEY, temperature=0.3)
        embeddings = OpenAIEmbeddings(api_key=settings.OPENAI_API_KEY)
        return llm, embeddings
    except Exception as exc:  # pragma: no cover
        logger.warning("Could not initialize LangChain OpenAI clients: %s", exc)
        return None, None


def answer_question(user, question: str, chat_history: list[dict] | None = None) -> dict:
    """
    Returns {"answer": str, "sources_used": int, "mode": "rag" | "fallback"}
    """
    llm, embeddings = _get_llm_and_embeddings()
    documents = _transactions_to_documents(user)

    if llm is None or embeddings is None or not documents:
        return {"answer": _fallback_analytics_answer(user, question), "sources_used": 0, "mode": "fallback"}

    try:
        from langchain_community.vectorstores import FAISS
        from langchain_core.documents import Document
        from langchain_core.messages import SystemMessage, HumanMessage

        docs = [Document(page_content=d) for d in documents]
        vectorstore = FAISS.from_documents(docs, embeddings)
        retriever = vectorstore.as_retriever(search_kwargs={"k": 8})
        relevant_docs = retriever.invoke(question)
        context = "\n".join(f"- {d.page_content}" for d in relevant_docs)

        system = (
            "You are a helpful personal-finance assistant. Answer the user's question using ONLY "
            "the financial context provided below. Be specific with numbers when possible. If the "
            "context doesn't contain enough information, say so clearly. Keep answers concise (2-5 sentences)."
        )
        history_text = ""
        if chat_history:
            history_text = "\n".join(f"{m['role']}: {m['content']}" for m in chat_history[-6:])

        human = f"Context:\n{context}\n\nConversation so far:\n{history_text}\n\nQuestion: {question}"
        response = llm.invoke([SystemMessage(content=system), HumanMessage(content=human)])
        return {"answer": response.content.strip(), "sources_used": len(relevant_docs), "mode": "rag"}
    except Exception as exc:
        logger.warning("RAG pipeline failed, falling back to analytics answer: %s", exc)
        return {"answer": _fallback_analytics_answer(user, question), "sources_used": 0, "mode": "fallback"}
