import random
from datetime import date, timedelta
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from accounts.models import Profile
from transactions.models import Transaction
from transactions.services.pipeline import run_anomaly_detection_for_user

MERCHANTS = {
    "groceries": ["Whole Foods", "Trader Joe's", "Kroger"],
    "rent": ["Landlord Payment"],
    "utilities": ["City Power & Light", "Internet Co"],
    "transport": ["Uber", "Shell Gas Station"],
    "dining": ["Starbucks", "Chipotle", "DoorDash"],
    "entertainment": ["Netflix", "AMC Theatres", "Spotify"],
    "shopping": ["Amazon", "Target"],
    "health": ["CVS Pharmacy", "Gold's Gym"],
    "subscriptions": ["iCloud Storage", "YouTube Premium"],
    "income": ["Employer Payroll"],
}

AMOUNT_RANGES = {
    "groceries": (-120, -30),
    "rent": (-1800, -1800),
    "utilities": (-150, -60),
    "transport": (-60, -10),
    "dining": (-45, -8),
    "entertainment": (-30, -10),
    "shopping": (-200, -20),
    "health": (-90, -15),
    "subscriptions": (-20, -5),
    "income": (3200, 3200),
}


class Command(BaseCommand):
    help = "Seeds a demo user with ~4 months of realistic transactions, including a few anomalies."

    def add_arguments(self, parser):
        parser.add_argument("--username", default="demo")
        parser.add_argument("--password", default="demopass123")

    def handle(self, *args, **options):
        username = options["username"]
        password = options["password"]

        user, created = User.objects.get_or_create(username=username, defaults={"email": f"{username}@example.com"})
        if created:
            user.set_password(password)
            user.save()
            Profile.objects.create(user=user, monthly_income=3200)
            self.stdout.write(self.style.SUCCESS(f"Created user '{username}' / '{password}'"))
        else:
            self.stdout.write(f"User '{username}' already exists, reseeding transactions...")
            Transaction.objects.filter(user=user).delete()

        today = date.today()
        start = today - timedelta(days=120)
        current = start
        created_count = 0

        while current <= today:
            # A couple of routine transactions most days
            if random.random() < 0.6:
                category = random.choice(list(MERCHANTS.keys() - {"income", "rent"}))
                merchant = random.choice(MERCHANTS[category])
                lo, hi = AMOUNT_RANGES[category]
                amount = round(random.uniform(lo, hi), 2)
                Transaction.objects.create(
                    user=user, date=current, merchant=merchant, description=f"{merchant} purchase",
                    amount=amount, category=category, category_source="rule",
                )
                created_count += 1

            # Monthly salary + rent
            if current.day == 1:
                Transaction.objects.create(
                    user=user, date=current, merchant="Employer Payroll", description="Monthly salary",
                    amount=3200, category="income", category_source="rule",
                )
                Transaction.objects.create(
                    user=user, date=current, merchant="Landlord Payment", description="Monthly rent",
                    amount=-1800, category="rent", category_source="rule",
                )
                created_count += 2

            current += timedelta(days=1)

        # Inject a handful of deliberate anomalies (unusually large purchases)
        anomaly_specs = [
            ("shopping", "Amazon", -950.00, today - timedelta(days=5)),
            ("dining", "Fancy Steakhouse", -320.00, today - timedelta(days=12)),
            ("travel", "Delta Airlines", -1200.00, today - timedelta(days=20)),
        ]
        for category, merchant, amount, d in anomaly_specs:
            Transaction.objects.create(
                user=user, date=d, merchant=merchant, description=f"{merchant} purchase",
                amount=amount, category=category, category_source="rule",
            )
            created_count += 1

        self.stdout.write(self.style.SUCCESS(f"Created {created_count} transactions."))

        alerts = run_anomaly_detection_for_user(user)
        self.stdout.write(self.style.SUCCESS(f"Anomaly detection created {alerts} alert(s)."))
        self.stdout.write(self.style.SUCCESS(f"Login with username='{username}' password='{password}'"))
