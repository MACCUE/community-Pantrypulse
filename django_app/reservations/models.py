import secrets
import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


def generate_pickup_code():
    return secrets.token_hex(3).upper()


class Recipient(models.Model):
    name = models.CharField(max_length=120)
    email = models.EmailField(unique=True)
    phone_number = models.CharField(max_length=20, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Listing(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Available"
        CLAIMED = "CLAIMED", "Claimed"

    title = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=80)
    total_quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    remaining_quantity = models.PositiveIntegerField()
    unit = models.CharField(max_length=40)
    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    expires_at = models.DateTimeField()
    pickup_start = models.DateTimeField()
    pickup_end = models.DateTimeField()
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.AVAILABLE
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="food_listings",
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["pickup_start", "title"]

    def __str__(self):
        return self.title

    @property
    def can_be_reserved(self):
        now = timezone.now()
        return (
            self.status == self.Status.AVAILABLE
            and self.remaining_quantity > 0
            and self.pickup_end > now
            and self.expires_at > now
        )


class Reservation(models.Model):
    class Status(models.TextChoices):
        RESERVED = "RESERVED", "Reserved"
        PICKED_UP = "PICKED_UP", "Picked up"
        CANCELLED = "CANCELLED", "Cancelled"
        NO_SHOW = "NO_SHOW", "No show"

    listing = models.ForeignKey(
        Listing, on_delete=models.PROTECT, related_name="reservations"
    )
    recipient = models.ForeignKey(
        Recipient, on_delete=models.PROTECT, related_name="reservations"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="reservations",
        null=True,
        blank=True,
    )
    quantity_claimed = models.PositiveIntegerField(
        validators=[MinValueValidator(1)]
    )
    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    pickup_at = models.DateTimeField()
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.RESERVED
    )
    pickup_code = models.CharField(max_length=6, default=generate_pickup_code, editable=False)
    reserved_at = models.DateTimeField(default=timezone.now)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-reserved_at"]

    def __str__(self):
        return f"{self.listing.title} for {self.recipient.name}"

    @property
    def total_price(self):
        return self.unit_price * self.quantity_claimed


def generate_merchant_reference():
    return uuid.uuid4().hex


def generate_payment_callback_token():
    return secrets.token_urlsafe(32)


class Payment(models.Model):
    class Method(models.TextChoices):
        MPESA = "MPESA", "M-Pesa STK Push"
        PESAPAL = "PESAPAL", "Card or Airtel Money"
        CASH_ON_DELIVERY = "CASH_ON_DELIVERY", "Payment on delivery"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PAID = "PAID", "Paid"
        FAILED = "FAILED", "Failed"
        REVERSED = "REVERSED", "Reversed"
        CASH_DUE = "CASH_DUE", "Cash due on delivery"
        REVIEW = "REVIEW", "Payment under review"

    reservation = models.ForeignKey(
        Reservation, on_delete=models.CASCADE, related_name="payments"
    )
    method = models.CharField(max_length=24, choices=Method.choices)
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.PENDING
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="KES")
    merchant_reference = models.CharField(
        max_length=50, unique=True, default=generate_merchant_reference
    )
    callback_token = models.CharField(
        max_length=64, default=generate_payment_callback_token
    )
    provider_checkout_id = models.CharField(
        max_length=100, blank=True, null=True, unique=True
    )
    provider_tracking_id = models.CharField(
        max_length=100, blank=True, null=True, unique=True
    )
    provider_receipt = models.CharField(max_length=100, blank=True)
    checkout_url = models.URLField(max_length=1000, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_method_display()} · {self.amount} {self.currency}"

    @property
    def is_settled(self):
        return self.status == self.Status.PAID
