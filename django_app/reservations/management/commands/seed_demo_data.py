from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from reservations.models import Listing


class Command(BaseCommand):
    help = "Create a small set of future-dated listings for the local demo."

    def handle(self, *args, **options):
        if Listing.objects.exists():
            self.stdout.write("Listings already exist; no demo data added.")
            return

        now = timezone.now()
        listings = [
            {
                "title": "Seasonal produce crate",
                "description": "A mix of fresh vegetables from a neighborhood grower.",
                "category": "Produce",
                "total_quantity": 8,
                "remaining_quantity": 8,
                "unit": "crates",
                "start_offset": timedelta(hours=2),
                "end_offset": timedelta(hours=8),
                "expiry_offset": timedelta(days=2),
            },
            {
                "title": "Beans and grains pantry box",
                "description": "Shelf-stable beans, lentils, and whole grains.",
                "category": "Pantry",
                "total_quantity": 12,
                "remaining_quantity": 12,
                "unit": "boxes",
                "start_offset": timedelta(days=1, hours=1),
                "end_offset": timedelta(days=1, hours=7),
                "expiry_offset": timedelta(days=30),
            },
            {
                "title": "Fresh fish family portions",
                "description": "Chilled fish portions. Please bring an insulated bag.",
                "category": "Seafood",
                "total_quantity": 5,
                "remaining_quantity": 5,
                "unit": "portions",
                "start_offset": timedelta(days=1, hours=2),
                "end_offset": timedelta(days=1, hours=6),
                "expiry_offset": timedelta(days=2),
            },
        ]
        for item in listings:
            start = now + item.pop("start_offset")
            end = now + item.pop("end_offset")
            expires = now + item.pop("expiry_offset")
            Listing.objects.create(
                **item,
                pickup_start=start,
                pickup_end=end,
                expires_at=expires,
            )
        self.stdout.write(self.style.SUCCESS(f"Created {len(listings)} demo listings."))
