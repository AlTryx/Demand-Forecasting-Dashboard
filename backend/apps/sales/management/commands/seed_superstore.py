import os
import secrets
from decimal import Decimal

import pandas as pd
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.businesses.models import Business
from apps.products.models import Product
from apps.sales.models import DailySales
from apps.users.models import BusinessUser

User = get_user_model()

STORES = 3
ITEMS = 20
PRICE = Decimal("19.99")
STARTING_STOCK = 500
ADMIN_PASSWORD_ENV = "SEED_ADMIN_PASSWORD"


def demo_business_name(store_id) -> str:
    return f"Demo store {store_id}"


class Command(BaseCommand):
    help = (
        "Loads demo sales from the Kaggle Store Item Demand dataset (train.csv) into "
        f"{STORES} demo stores with {ITEMS} products each. Only runs with DEBUG=True. "
        "Re-running replaces the demo stores and leaves every other business alone."
    )

    def add_arguments(self, parser):
        parser.add_argument("csv_path", type=str, help="Path to train.csv")

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_superstore only runs with DEBUG=True; it deletes and recreates demo data.")

        #Load the csv Kaggle data
        try:
            df = pd.read_csv(options["csv_path"], parse_dates=["date"])
        except FileNotFoundError:
            raise CommandError(f"File not found: {options['csv_path']}")

        stores = sorted(df["store"].unique())[:STORES]
        items = sorted(df["item"].unique())[:ITEMS]
        rows = df[df["store"].isin(stores) & df["item"].isin(items)]

        with transaction.atomic():
            Business.objects.filter(name__in=[demo_business_name(s) for s in stores]).delete()
            admin, password = self._get_or_create_admin()

            product_ids = {}
            for store_id in stores:
                business = Business.objects.create(name=demo_business_name(store_id))
                membership = BusinessUser.objects.create(
                    user=admin, business=business, role=BusinessUser.Roles.OWNER
                )
                business.owner = membership
                business.save(update_fields=["owner"])
                if admin.active_business_id is None:
                    admin.active_business = business
                    admin.save(update_fields=["active_business"])

                for item_id in items:
                    product = Product.objects.create(
                        business=business,
                        name=f"Item ID-{item_id}",
                        category="Basic stock",
                        price=PRICE,
                        current_stock=STARTING_STOCK,
                    )
                    product_ids[(store_id, item_id)] = (business.id, product.id)

            DailySales.objects.bulk_create(
                [
                    DailySales(
                        business_id=product_ids[(row.store, row.item)][0],
                        product_id=product_ids[(row.store, row.item)][1],
                        date=row.date.date(),
                        units=int(row.sales),
                        revenue=PRICE * int(row.sales),
                    )
                    for row in rows.itertuples(index=False)
                ],
                batch_size=5_000,
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(stores)} demo stores, {len(product_ids)} products, {len(rows)} days of sales."
            )
        )
        if password:
            self.stdout.write(f"Created superuser '{admin.username}' with password: {password}")

    def _get_or_create_admin(self):
        admin = User.objects.filter(is_superuser=True).order_by("id").first()
        if admin:
            return admin, None
        env_password = os.environ.get(ADMIN_PASSWORD_ENV)
        password = env_password or secrets.token_urlsafe(12)
        admin = User.objects.create_superuser(
            username="admin",
            email="admin@dashboard.com",
            password=password,
            first_name="Admin",
            last_name="User",
        )
        return admin, None if env_password else password
