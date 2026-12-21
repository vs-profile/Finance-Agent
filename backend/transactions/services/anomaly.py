"""
Real-time anomaly detection for spending transactions.

Uses scikit-learn's IsolationForest, trained per-user on historical transaction
features (amount, day-of-week, category frequency, rolling category average),
to flag unusual transactions. Generates a natural-language alert (LLM if
available, template-based fallback otherwise) for every flagged transaction.
"""
import logging
import numpy as np
import pandas as pd
from django.conf import settings
from sklearn.ensemble import IsolationForest

logger = logging.getLogger(__name__)

MIN_TRANSACTIONS_FOR_MODEL = 15


def _build_feature_frame(transactions_qs) -> pd.DataFrame:
    rows = []
    for t in transactions_qs:
        rows.append(
            {
                "id": t.id,
                "amount": float(t.amount),
                "abs_amount": abs(float(t.amount)),
                "category": t.category,
                "day_of_week": t.date.weekday(),
                "date": t.date,
            }
        )
    df = pd.DataFrame(rows)
    if df.empty:
        return df

    # Category-relative z-score-ish feature: how far this amount is from the
    # user's average spend in that category.
    cat_avg = df.groupby("category")["abs_amount"].transform("mean")
    cat_std = df.groupby("category")["abs_amount"].transform("std").fillna(1.0).replace(0, 1.0)
    df["category_deviation"] = (df["abs_amount"] - cat_avg) / cat_std
    return df


def detect_anomalies_for_user(user, lookback_qs) -> list[dict]:
    """
    Runs IsolationForest over a user's recent transactions.
    Returns a list of dicts: {id, is_anomaly, anomaly_score}
    """
    df = _build_feature_frame(lookback_qs)
    if df.empty or len(df) < MIN_TRANSACTIONS_FOR_MODEL:
        return []

    features = df[["abs_amount", "day_of_week", "category_deviation"]].fillna(0)

    model = IsolationForest(
        n_estimators=200,
        contamination=0.06,  # assume ~6% of transactions are anomalous
        random_state=42,
    )
    model.fit(features)

    raw_scores = model.decision_function(features)  # higher = more normal
    predictions = model.predict(features)  # -1 = anomaly, 1 = normal

    # Normalize scores to 0 (normal) - 1 (very anomalous) for readability
    normalized = 1 - (raw_scores - raw_scores.min()) / (raw_scores.max() - raw_scores.min() + 1e-9)

    results = []
    for idx, row in df.reset_index(drop=True).iterrows():
        results.append(
            {
                "id": int(row["id"]),
                "is_anomaly": bool(predictions[idx] == -1),
                "anomaly_score": float(round(normalized[idx], 3)),
                "category_deviation": float(round(row["category_deviation"], 2)),
            }
        )
    return results


def _get_llm():
    if not settings.OPENAI_API_KEY:
        return None
    try:
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(model=settings.OPENAI_MODEL, api_key=settings.OPENAI_API_KEY, temperature=0.4)
    except Exception as exc:  # pragma: no cover
        logger.warning("Could not initialize ChatOpenAI for alerts: %s", exc)
        return None


def generate_alert_message(transaction, category_deviation: float) -> str:
    """Generates a natural-language budgeting alert for an anomalous transaction."""
    llm = _get_llm()
    template_msg = (
        f"Heads up: your {transaction.get_category_display().lower()} spend of "
        f"{abs(float(transaction.amount)):.2f} at {transaction.merchant} on {transaction.date} "
        f"is unusually high compared to your typical spending in that category. "
        f"Consider reviewing this transaction or adjusting your budget for {transaction.get_category_display().lower()}."
    )
    if llm is None:
        return template_msg

    try:
        from langchain_core.messages import SystemMessage, HumanMessage

        system = (
            "You are a friendly personal-finance assistant. Write a short (2-3 sentence), "
            "specific, encouraging natural-language alert for the user about one unusual "
            "transaction, and suggest one concrete budgeting action. No markdown."
        )
        human = (
            f"Merchant: {transaction.merchant}\nCategory: {transaction.get_category_display()}\n"
            f"Amount: {transaction.amount}\nDate: {transaction.date}\n"
            f"How far this deviates from the user's usual spend in this category (z-like score): {category_deviation}"
        )
        response = llm.invoke([SystemMessage(content=system), HumanMessage(content=human)])
        return response.content.strip() or template_msg
    except Exception as exc:
        logger.warning("LLM alert generation failed, using template: %s", exc)
        return template_msg
