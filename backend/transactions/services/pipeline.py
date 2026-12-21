"""Orchestrates the agentic pipeline: categorize -> detect anomalies -> raise alerts."""
from transactions.models import Transaction, Alert
from .categorizer import categorize_transaction
from .anomaly import detect_anomalies_for_user, generate_alert_message


def process_new_transaction(transaction: Transaction) -> Transaction:
    """Runs the full pipeline on a single newly-created transaction and saves it."""
    # 1. Auto-categorize via the LLM agent (falls back to rules automatically)
    categorize_transaction(transaction)
    transaction.save()

    # 2. Re-run anomaly detection across the user's recent transactions
    run_anomaly_detection_for_user(transaction.user)
    transaction.refresh_from_db()
    return transaction


def run_anomaly_detection_for_user(user, limit: int = 500) -> int:
    """Runs IsolationForest over the user's recent transactions, flags anomalies,
    and creates natural-language Alert objects for newly-flagged ones.
    Returns number of alerts created.
    """
    qs = Transaction.objects.filter(user=user).order_by("-date")[:limit]
    results = detect_anomalies_for_user(user, qs)
    if not results:
        return 0

    result_map = {r["id"]: r for r in results}
    alerts_created = 0

    for txn in qs:
        r = result_map.get(txn.id)
        if not r:
            continue

        was_anomaly = txn.is_anomaly
        txn.is_anomaly = r["is_anomaly"]
        txn.anomaly_score = r["anomaly_score"]

        if r["is_anomaly"] and not was_anomaly:
            message = generate_alert_message(txn, r["category_deviation"])
            txn.anomaly_reason = message
            Alert.objects.create(
                user=user,
                transaction=txn,
                title=f"Unusual {txn.get_category_display()} spend detected",
                message=message,
                severity="warning" if r["anomaly_score"] < 0.85 else "critical",
            )
            alerts_created += 1

        txn.save(update_fields=["is_anomaly", "anomaly_score", "anomaly_reason"])

    return alerts_created
