from rest_framework import serializers
from .models import Budget


class BudgetSerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    spent = serializers.SerializerMethodField()
    percent_used = serializers.SerializerMethodField()

    class Meta:
        model = Budget
        fields = ["id", "category", "category_display", "monthly_limit", "spent", "percent_used", "created_at", "updated_at"]

    def get_spent(self, obj):
        from django.db.models import Sum
        from datetime import date
        from transactions.models import Transaction

        today = date.today()
        total = Transaction.objects.filter(
            user=obj.user, category=obj.category, amount__lt=0,
            date__year=today.year, date__month=today.month,
        ).aggregate(total=Sum("amount"))["total"] or 0
        return abs(float(total))

    def get_percent_used(self, obj):
        spent = self.get_spent(obj)
        limit = float(obj.monthly_limit) or 1
        return round((spent / limit) * 100, 1)
