from django.db.models import Sum, Q
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Transaction, Alert, CATEGORY_CHOICES
from .serializers import (
    TransactionSerializer,
    TransactionCreateSerializer,
    AlertSerializer,
    SummarySerializer,
)
from .services.pipeline import process_new_transaction, run_anomaly_detection_for_user


class TransactionViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = TransactionSerializer

    def get_queryset(self):
        qs = Transaction.objects.filter(user=self.request.user)
        category = self.request.query_params.get("category")
        is_anomaly = self.request.query_params.get("is_anomaly")
        search = self.request.query_params.get("search")
        if category:
            qs = qs.filter(category=category)
        if is_anomaly is not None:
            qs = qs.filter(is_anomaly=is_anomaly.lower() == "true")
        if search:
            qs = qs.filter(Q(merchant__icontains=search) | Q(description__icontains=search))
        return qs

    def create(self, request, *args, **kwargs):
        serializer = TransactionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        transaction = serializer.save(user=request.user)

        # If the user supplied a category manually, respect it; otherwise let
        # the agentic pipeline auto-categorize + run anomaly detection.
        if request.data.get("category"):
            transaction.category_source = "manual"
            transaction.save()
            run_anomaly_detection_for_user(request.user)
            transaction.refresh_from_db()
        else:
            transaction = process_new_transaction(transaction)

        return Response(TransactionSerializer(transaction).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"])
    def bulk_import(self, request):
        """Accepts a list of transactions and runs the full pipeline on each."""
        items = request.data if isinstance(request.data, list) else request.data.get("transactions", [])
        created = []
        for item in items:
            serializer = TransactionCreateSerializer(data=item)
            serializer.is_valid(raise_exception=True)
            txn = serializer.save(user=request.user)
            if not item.get("category"):
                from .services.categorizer import categorize_transaction
                categorize_transaction(txn)
            else:
                txn.category_source = "manual"
            txn.save()
            created.append(txn)

        run_anomaly_detection_for_user(request.user)
        return Response(TransactionSerializer(created, many=True).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"])
    def summary(self, request):
        qs = self.get_queryset()
        income = qs.filter(amount__gt=0).aggregate(total=Sum("amount"))["total"] or 0
        expenses = qs.filter(amount__lt=0).aggregate(total=Sum("amount"))["total"] or 0
        by_category = {}
        for code, label in CATEGORY_CHOICES:
            total = qs.filter(category=code, amount__lt=0).aggregate(total=Sum("amount"))["total"] or 0
            if total:
                by_category[code] = abs(float(total))
        data = {
            "total_income": income,
            "total_expenses": abs(expenses),
            "net": income + expenses,
            "by_category": by_category,
            "anomaly_count": qs.filter(is_anomaly=True).count(),
        }
        return Response(SummarySerializer(data).data)

    @action(detail=False, methods=["post"])
    def rerun_anomaly_detection(self, request):
        count = run_anomaly_detection_for_user(request.user)
        return Response({"new_alerts_created": count})


class AlertViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = AlertSerializer
    http_method_names = ["get", "patch", "delete"]

    def get_queryset(self):
        return Alert.objects.filter(user=self.request.user)
