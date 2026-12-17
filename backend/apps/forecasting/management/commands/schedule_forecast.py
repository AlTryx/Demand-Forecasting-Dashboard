import datetime
import logging
import time

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone

logger = logging.getLogger("apps.forecasting.schedule_forecast")


def next_run(now, weekday, hour):
    candidate = now.replace(hour=hour, minute=0, second=0, microsecond=0)
    candidate += datetime.timedelta(days=(weekday - now.weekday()) % 7)
    if candidate <= now:
        candidate += datetime.timedelta(days=7)
    return candidate


class Command(BaseCommand):
    help = (
        "Runs run_forecast once a week and keeps running. Failed runs are logged and "
        "the previous forecasts stay in place. Times are UTC."
    )

    def add_arguments(self, parser):
        parser.add_argument("--weekday", type=int, default=0, choices=range(7), help="0 = Monday (default)")
        parser.add_argument("--hour", type=int, default=3, choices=range(24), help="Hour of day, UTC (default 3)")

    def handle(self, *args, **options):
        weekday, hour = options["weekday"], options["hour"]
        try:
            while True:
                due = next_run(timezone.now(), weekday, hour)
                logger.info("Next forecast run at %s", due.isoformat())
                time.sleep(max(0.0, (due - timezone.now()).total_seconds()))
                self.run_once()
        except KeyboardInterrupt:
            logger.info("Scheduler stopped")

    @staticmethod
    def run_once():
        try:
            call_command("run_forecast")
        except Exception:
            logger.exception("Scheduled forecast run failed; previous forecasts are kept")
