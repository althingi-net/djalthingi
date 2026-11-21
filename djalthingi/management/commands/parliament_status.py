from django.core.management.base import BaseCommand
from django.utils import timezone
from tabulate import tabulate

from djalthingi.models import Parliament


def _fmt(value, with_time=False):
    if value is None:
        return "-"
    value = timezone.localtime(value)
    return value.strftime("%Y-%m-%d %H:%M" if with_time else "%Y-%m-%d")


class Command(BaseCommand):

    help = "Shows all Parliaments recorded in the database, ordered by parliament_num."

    def handle(self, *args, **options):
        parliaments = Parliament.objects.order_by("parliament_num")

        rows = [
            [
                parliament.parliament_num,
                parliament.era,
                _fmt(parliament.timing_start),
                _fmt(parliament.timing_end),
                _fmt(parliament.last_full_update, with_time=True),
                parliament.last_full_update_version or "-",
            ]
            for parliament in parliaments
        ]

        if not rows:
            self.stdout.write("No Parliaments recorded.")
            return

        self.stdout.write(
            tabulate(
                rows,
                headers=[
                    "Nr.",
                    "Era",
                    "Start",
                    "End",
                    "Last full update",
                    "Version",
                ],
            )
        )
