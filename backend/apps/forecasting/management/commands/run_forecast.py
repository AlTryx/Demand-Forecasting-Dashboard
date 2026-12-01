import logging

from django.core.management.base import BaseCommand, CommandError

from apps.businesses.models import Business
from apps.forecasting.services import ForecastingService

logger = logging.getLogger("apps.forecasting.run_forecast")


class Command(BaseCommand):
    help = (
        "Forecasts next week's demand for every business that has sales, or for one "
        "business with --business. Exits with status 1 if any business fails."
    )

    def add_arguments(self, parser):
        parser.add_argument("--business", type=int, help="Only forecast this business id")

    def handle(self, *args, **options):
        if options["business"] is not None:
            businesses = Business.objects.filter(pk=options["business"])
            if not businesses.exists():
                raise CommandError(f"Business {options['business']} does not exist.")
        else:
            businesses = Business.objects.filter(daily_sales__isnull=False).distinct()

        businesses = list(businesses.order_by("id"))
        if not businesses:
            logger.warning("No business has sales yet; nothing to forecast")
            return

        failed = []
        for business in businesses:
            try:
                saved = ForecastingService.run_for_business(business)
            except Exception:
                logger.exception("Forecast failed for business %s (%s)", business.id, business.name)
                failed.append(business.id)
                continue
            logger.info("Business %s (%s): saved %d forecasts", business.id, business.name, saved)

        if failed:
            raise CommandError(f"Forecast failed for {len(failed)} of {len(businesses)} businesses: {failed}")
        logger.info("Forecast finished for %d businesses", len(businesses))
