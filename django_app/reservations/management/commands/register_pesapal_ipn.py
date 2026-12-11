from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import ImproperlyConfigured

from reservations.payment_gateways import PaymentGatewayError, register_pesapal_ipn


class Command(BaseCommand):
    help = "Register the configured public Pesapal IPN callback and print its ID."

    def handle(self, *args, **options):
        if not settings.PAYMENT_PUBLIC_BASE_URL:
            raise CommandError("Set PAYMENT_PUBLIC_BASE_URL in django_app/.env.")
        if not settings.PAYMENT_WEBHOOK_SECRET:
            raise CommandError("Set PAYMENT_WEBHOOK_SECRET in django_app/.env.")
        try:
            ipn_id = register_pesapal_ipn()
        except (PaymentGatewayError, ImproperlyConfigured) as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS(f"Pesapal IPN ID: {ipn_id}"))
        self.stdout.write(
            "Add this value as PESAPAL_IPN_ID in django_app/.env, then restart Django."
        )
