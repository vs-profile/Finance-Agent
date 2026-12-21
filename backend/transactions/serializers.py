from rest_framework import serializers
from .models import Transaction, Alert


class TransactionSerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        model = Transaction
        fields = [
            "id", "date", "merchant", "description", "amount",
            "category", "category_display", "category_source",
            "is_anomaly", "anomaly_score", "anomaly_reason", "created_at",
        ]
        read_only_fields = ["category_source", "is_anomaly", "anomaly_score", "anomaly_reason", "created_at"]


class TransactionCreateSerializer(serializers.ModelSerializer):
    """Category is optional on input — the agent will auto-categorize if omitted."""

    category = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        model = Transaction
        fields = ["date", "merchant", "description", "amount", "category"]


class AlertSerializer(serializers.ModelSerializer):
    class Meta:
        model = Alert
        fields = ["id", "transaction", "title", "message", "severity", "is_read", "created_at"]
        read_only_fields = ["title", "message", "severity", "created_at"]


class SummarySerializer(serializers.Serializer):
    total_income = serializers.DecimalField(max_digits=12, decimal_places=2)
    total_expenses = serializers.DecimalField(max_digits=12, decimal_places=2)
    net = serializers.DecimalField(max_digits=12, decimal_places=2)
    by_category = serializers.DictField()
    anomaly_count = serializers.IntegerField()
