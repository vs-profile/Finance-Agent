"""
Agentic transaction categorizer.

Uses a LangChain + OpenAI chat model to classify a transaction's merchant/description
into one of the app's fixed categories, returning structured JSON. Falls back to a
deterministic keyword-rule classifier when no OPENAI_API_KEY is configured (or the
API call fails), so the project runs end-to-end without any external dependency.
"""
import json
import logging
from django.conf import settings

from transactions.models import CATEGORY_CHOICES

logger = logging.getLogger(__name__)

VALID_CATEGORIES = [c[0] for c in CATEGORY_CHOICES]

# ---------------------------------------------------------------------------
# Rule-based fallback (also used to pre-seed / sanity-check LLM output)
# ---------------------------------------------------------------------------
_KEYWORD_RULES = {
    "groceries": ["walmart", "kroger", "grocery", "supermarket", "whole foods", "trader joe", "big bazaar", "reliance fresh", "dmart"],
    "rent": ["rent", "landlord", "leasing", "housing society"],
    "utilities": ["electric", "utility", "water bill", "gas bill", "internet", "broadband", "wifi", "power company"],
    "transport": ["uber", "lyft", "ola", "taxi", "fuel", "petrol", "gas station", "metro", "parking", "bus fare"],
    "dining": ["restaurant", "cafe", "coffee", "starbucks", "zomato", "swiggy", "doordash", "mcdonald", "pizza", "food delivery"],
    "entertainment": ["netflix", "spotify", "movie", "cinema", "hotstar", "prime video", "concert", "game"],
    "shopping": ["amazon", "flipkart", "mall", "shopping", "myntra", "ebay", "clothing", "electronics store"],
    "health": ["pharmacy", "hospital", "clinic", "doctor", "gym", "fitness", "medical"],
    "travel": ["airline", "flight", "hotel", "airbnb", "booking.com", "makemytrip", "train ticket"],
    "subscriptions": ["subscription", "membership", "prime membership", "icloud", "youtube premium"],
    "income": ["salary", "payroll", "deposit", "refund", "interest earned", "dividend"],
    "transfer": ["transfer", "savings", "mutual fund", "sip", "investment"],
    "education": ["tuition", "school fee", "course", "udemy", "coursera", "university"],
    "insurance": ["insurance", "premium payment"],
}


def rule_based_categorize(merchant: str, description: str = "") -> str:
    text = f"{merchant} {description}".lower()
    for category, keywords in _KEYWORD_RULES.items():
        if any(kw in text for kw in keywords):
            return category
    return "other"


# ---------------------------------------------------------------------------
# LLM-based agent
# ---------------------------------------------------------------------------
_SYSTEM_PROMPT = """You are a financial transaction categorization agent.
Given a transaction's merchant name, description, and amount, classify it into
exactly ONE of these categories: {categories}.

Respond ONLY with strict JSON, no markdown, no commentary, in this exact shape:
{{"category": "<one of the allowed categories>", "confidence": <0-1 float>, "reasoning": "<one short sentence>"}}
"""


def _get_llm():
    if not settings.OPENAI_API_KEY:
        return None
    try:
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=settings.OPENAI_MODEL,
            api_key=settings.OPENAI_API_KEY,
            temperature=0,
        )
    except Exception as exc:  # pragma: no cover - import/env issues
        logger.warning("Could not initialize ChatOpenAI: %s", exc)
        return None


def llm_categorize(merchant: str, description: str, amount: float) -> dict:
    """Returns {'category', 'confidence', 'reasoning', 'source'}."""
    llm = _get_llm()
    if llm is None:
        category = rule_based_categorize(merchant, description)
        return {"category": category, "confidence": 0.6, "reasoning": "Rule-based fallback (no OPENAI_API_KEY set).", "source": "rule"}

    try:
        from langchain_core.messages import SystemMessage, HumanMessage

        prompt = _SYSTEM_PROMPT.format(categories=", ".join(VALID_CATEGORIES))
        user_msg = f"Merchant: {merchant}\nDescription: {description}\nAmount: {amount}"
        response = llm.invoke([SystemMessage(content=prompt), HumanMessage(content=user_msg)])
        raw = response.content.strip()
        raw = raw.replace("```json", "").replace("```", "").strip()
        parsed = json.loads(raw)
        category = parsed.get("category", "other")
        if category not in VALID_CATEGORIES:
            category = rule_based_categorize(merchant, description)
        return {
            "category": category,
            "confidence": float(parsed.get("confidence", 0.7)),
            "reasoning": parsed.get("reasoning", ""),
            "source": "llm",
        }
    except Exception as exc:
        logger.warning("LLM categorization failed, falling back to rules: %s", exc)
        category = rule_based_categorize(merchant, description)
        return {"category": category, "confidence": 0.5, "reasoning": f"Fallback after LLM error: {exc}", "source": "rule"}


def categorize_transaction(transaction) -> None:
    """Categorizes a Transaction instance in-place (does not save)."""
    result = llm_categorize(transaction.merchant, transaction.description, float(transaction.amount))
    transaction.category = result["category"]
    transaction.category_source = result["source"]
