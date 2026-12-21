from django.contrib import admin
from .models import Transaction, Alert


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ["date", "user", "merchant", "amount", "category", "is_anomaly"]
    list_filter = ["category", "is_anomaly", "category_source"]
    search_fields = ["merchant", "description"]


@admin.register(Alert)
class AlertAdmin(admin.ModelAdmin):
    list_display = ["user", "title", "severity", "is_read", "created_at"]
    list_filter = ["severity", "is_read"]
