from django.conf import settings
from django.db import models
from transactions.models import CATEGORY_CHOICES


class Budget(models.Model):
    """A monthly spending limit per category."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="budgets")
    category = models.CharField(max_length=32, choices=CATEGORY_CHOICES)
    monthly_limit = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ["user", "category"]

    def __str__(self):
        return f"{self.user.username} | {self.category} | {self.monthly_limit}"
