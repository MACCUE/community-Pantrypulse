import json
import secrets
from functools import wraps

from django.contrib.auth import login as auth_login
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, PermissionDenied
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from decimal import Decimal, InvalidOperation

from .forms import (
    ListingForm,
    PaymentChoiceForm,
    PickupDeskForm,
    RecipientForm,
    RecipientSignUpForm,
    ReservationEditForm,
    ReservationForm,
    ReservationStatusForm,
)
from .models import Listing, Payment, Recipient, Reservation
from .payment_gateways import (
    PaymentGatewayError,
    normalize_kenyan_phone,
    pesapal_transaction_status,
    start_mpesa_stk,
    start_pesapal_checkout,
    verify_mpesa_stk,
)


def staff_required(view_func):
    @login_required
    @wraps(view_func)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_staff:
            raise PermissionDenied
        return view_func(request, *args, **kwargs)

    return wrapped


def reservations_for_user(user):
    reservations = Reservation.objects.select_related("listing", "recipient")
    if user.is_staff:
        return reservations
    return reservations.filter(created_by=user)


def signup(request):
    if request.user.is_authenticated:
        return redirect("reservations:home")

    form = RecipientSignUpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        auth_login(request, user)
        messages.success(request, "Your PantryPulse account is ready.")
        next_url = request.POST.get("next", "")
        if next_url and url_has_allowed_host_and_scheme(
            next_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return redirect(next_url)
        return redirect("reservations:home")

    return render(request, "registration/signup.html", {"form": form})


def reservation_list(request):
    listings = Listing.objects.all()
    reservations = (
        reservations_for_user(request.user)
        if request.user.is_authenticated
        else Reservation.objects.none()
    )
    pickup_form = PickupDeskForm() if request.user.is_staff else None
    return render(
        request,
        "reservations/home.html",
        {
            "listings": listings,
            "reservations": reservations,
            "pickup_form": pickup_form,
            "show_account_notice": (
                request.GET.get("account_notice") == "1"
                and not request.user.is_authenticated
            ),
        },
    )


@login_required
def reservation_create(request, listing_id):
    listing = get_object_or_404(Listing, pk=listing_id)
    if not listing.can_be_reserved:
        messages.error(request, "This listing is no longer available to reserve.")
        return redirect("reservations:home")

    recipient_email = None if request.user.is_staff else request.user.email
    form = ReservationForm(
        request.POST or None,
        listing=listing,
        recipient_email=recipient_email,
        initial={
            "recipient_name": request.user.get_full_name()
            or request.user.get_username()
        },
    )
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            listing = Listing.objects.select_for_update().get(pk=listing.pk)
            if not listing.can_be_reserved:
                form.add_error(None, "This listing is no longer available.")
            elif form.cleaned_data["quantity"] > listing.remaining_quantity:
                form.add_error(
                    "quantity",
                    f"Only {listing.remaining_quantity} {listing.unit} remain.",
                )
            else:
                recipient, _ = Recipient.objects.get_or_create(
                    email=form.cleaned_data["recipient_email"].strip().lower(),
                    defaults={"name": form.cleaned_data["recipient_name"]},
                )
                if recipient.name != form.cleaned_data["recipient_name"]:
                    recipient.name = form.cleaned_data["recipient_name"]
                if form.cleaned_data["recipient_phone"]:
                    recipient.phone_number = form.cleaned_data["recipient_phone"]
                recipient.save(update_fields=["name", "phone_number"])
                reservation = Reservation.objects.create(
                    listing=listing,
                    recipient=recipient,
                    created_by=request.user,
                    quantity_claimed=form.cleaned_data["quantity"],
                    unit_price=listing.unit_price,
                    pickup_at=form.cleaned_data["pickup_at"],
                    pickup_code=secrets.token_hex(3).upper(),
                )
                listing.remaining_quantity -= reservation.quantity_claimed
                if listing.remaining_quantity == 0:
                    listing.status = Listing.Status.CLAIMED
                listing.save(update_fields=["remaining_quantity", "status"])
                if listing.unit_price > 0:
                    return redirect(
                        "reservations:payment_start", reservation_id=reservation.pk
                    )
                messages.success(request, "Reservation created successfully.")
                return redirect("reservations:detail", pk=reservation.pk)

    return render(
        request,
        "reservations/reservation_form.html",
        {"form": form, "listing": listing},
    )


@login_required
def reservation_detail(request, pk):
    reservation = get_object_or_404(reservations_for_user(request.user), pk=pk)
    form = ReservationStatusForm(is_staff=request.user.is_staff)
    if request.method == "POST":
        form = ReservationStatusForm(
            request.POST, is_staff=request.user.is_staff
        )
        if form.is_valid():
            requested_status = form.cleaned_data["status"]
            code = form.cleaned_data["pickup_code"]
            success, error = update_reservation_status(
                reservation, requested_status, code
            )
            if success:
                messages.success(
                    request,
                    f"Reservation marked {requested_status.replace('_', ' ').lower()}.",
                )
                return redirect("reservations:detail", pk=reservation.pk)
            if error == "code":
                form.add_error("pickup_code", "Enter the correct pickup code.")
            elif error == "unpaid":
                form.add_error(
                    None,
                    "Payment must be completed before pickup can be marked complete.",
                )
            elif error == "paid":
                form.add_error(
                    None,
                    "This reservation has a completed payment. Contact the administrator to request a refund before cancelling.",
                )
            elif error == "pending":
                form.add_error(
                    None,
                    "Wait for the pending online payment to finish before cancelling.",
                )
            else:
                form.add_error(None, "Only active reservations can change status.")

    reservation.refresh_from_db()
    reservation.listing.refresh_from_db()
    return render(
        request,
        "reservations/reservation_detail.html",
        {
            "reservation": reservation,
            "form": form,
            "payments": reservation.payments.all(),
            "reservation_total": (
                reservation.total_price
            ),
            "has_paid_payment": reservation.payments.filter(
                status=Payment.Status.PAID
            ).exists(),
        },
    )


def update_reservation_status(reservation, new_status, pickup_code=""):
    with transaction.atomic():
        reservation = Reservation.objects.select_for_update().get(pk=reservation.pk)
        if reservation.status != Reservation.Status.RESERVED:
            return False, "inactive"
        if (
            new_status == Reservation.Status.PICKED_UP
            and pickup_code.strip().upper() != reservation.pickup_code
        ):
            return False, "code"
        if new_status == Reservation.Status.PICKED_UP:
            paid_payment = reservation.payments.filter(
                status=Payment.Status.PAID
            ).exists()
            cash_payment = reservation.payments.filter(
                method=Payment.Method.CASH_ON_DELIVERY,
                status=Payment.Status.CASH_DUE,
            ).first()
            unpaid_online = reservation.payments.filter(
                status__in=[Payment.Status.PENDING, Payment.Status.FAILED]
            ).exclude(method=Payment.Method.CASH_ON_DELIVERY).exists()
            if not paid_payment and not cash_payment and (
                reservation.listing.unit_price > 0 or unpaid_online
            ):
                return False, "unpaid"
        if new_status == Reservation.Status.CANCELLED:
            if reservation.payments.filter(status=Payment.Status.PAID).exists():
                return False, "paid"
            if reservation.payments.filter(
                status__in=[Payment.Status.PENDING, Payment.Status.REVIEW]
            ).exclude(method=Payment.Method.CASH_ON_DELIVERY).exists():
                return False, "pending"

        reservation.status = new_status
        if new_status == Reservation.Status.PICKED_UP:
            reservation.completed_at = timezone.now()
            reservation.save(update_fields=["status", "completed_at"])
        else:
            reservation.save(update_fields=["status"])

        if new_status == Reservation.Status.PICKED_UP:
            cash_payment = reservation.payments.filter(
                method=Payment.Method.CASH_ON_DELIVERY,
                status=Payment.Status.CASH_DUE,
            ).first()
            if cash_payment:
                cash_payment.status = Payment.Status.PAID
                cash_payment.paid_at = timezone.now()
                cash_payment.save(update_fields=["status", "paid_at", "updated_at"])

        if new_status == Reservation.Status.CANCELLED:
            listing = Listing.objects.select_for_update().get(
                pk=reservation.listing_id
            )
            listing.remaining_quantity = min(
                listing.total_quantity,
                listing.remaining_quantity + reservation.quantity_claimed,
            )
            if listing.remaining_quantity > 0:
                listing.status = Listing.Status.AVAILABLE
            listing.save(update_fields=["remaining_quantity", "status"])
    return True, None


@staff_required
def pickup_desk(request):
    if request.method != "POST":
        return redirect("reservations:home")
    form = PickupDeskForm(request.POST)
    if form.is_valid():
        success, error = update_reservation_status(
            form.cleaned_data["reservation"],
            Reservation.Status.PICKED_UP,
            form.cleaned_data["pickup_code"],
        )
        if success:
            messages.success(request, "Pickup completed successfully.")
            return redirect("reservations:home")
        if error == "code":
            form.add_error("pickup_code", "Enter the correct pickup code.")
        elif error == "unpaid":
            form.add_error(
                None,
                "Payment must be completed before pickup can be marked complete.",
            )
        elif error == "paid":
            form.add_error(
                None,
                "This reservation has a completed payment. Contact the administrator to request a refund before cancelling.",
            )
        elif error == "pending":
            form.add_error(
                None,
                "Wait for the pending online payment to finish before cancelling.",
            )
        else:
            form.add_error("reservation", "This reservation is no longer active.")
    return render(
        request,
        "reservations/home.html",
        {
            "listings": Listing.objects.all(),
            "reservations": Reservation.objects.select_related(
                "listing", "recipient"
            ),
            "pickup_form": form,
        },
    )


@staff_required
def manage_data(request):
    return render(
        request,
        "reservations/manage.html",
        {
            "listings": Listing.objects.all(),
            "recipients": Recipient.objects.all(),
            "reservations": Reservation.objects.select_related(
                "listing", "recipient"
            ),
            "staff_management": True,
        },
    )


@login_required
def my_listings(request):
    return render(
        request,
        "reservations/manage.html",
        {
            "listings": request.user.food_listings.all(),
            "staff_management": False,
        },
    )


@staff_required
def listing_form(request, pk=None):
    listing = get_object_or_404(Listing, pk=pk) if pk is not None else None
    form = ListingForm(request.POST or None, instance=listing)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            if listing is None:
                saved_listing = form.save(commit=False)
                saved_listing.remaining_quantity = saved_listing.total_quantity
                saved_listing.status = Listing.Status.AVAILABLE
                saved_listing.save()
            else:
                current = Listing.objects.select_for_update().get(pk=listing.pk)
                occupied_quantity = current.total_quantity - current.remaining_quantity
                new_total = form.cleaned_data["total_quantity"]
                if new_total < occupied_quantity:
                    form.add_error(
                        "total_quantity",
                        f"Quantity cannot be less than {occupied_quantity} units already reserved or picked up.",
                    )
                else:
                    saved_listing = form.save(commit=False)
                    saved_listing.remaining_quantity = new_total - occupied_quantity
                    saved_listing.status = (
                        Listing.Status.CLAIMED
                        if saved_listing.remaining_quantity == 0
                        else Listing.Status.AVAILABLE
                    )
                    saved_listing.save()
            if not form.errors:
                messages.success(
                    request,
                    "Listing saved successfully."
                    if listing is None
                    else "Listing updated successfully.",
                )
                return redirect("reservations:manage")
    return render(
        request,
        "reservations/object_form.html",
        {
            "form": form,
            "title": "Create food listing" if listing is None else "Edit food listing",
            "back_url": "reservations:manage",
        },
    )


@login_required
def my_listing_form(request, pk=None):
    listing = None
    if pk is not None:
        listing = get_object_or_404(
            Listing.objects.filter(created_by=request.user), pk=pk
        )

    form = ListingForm(request.POST or None, instance=listing)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            if listing is None:
                saved_listing = form.save(commit=False)
                saved_listing.created_by = request.user
                saved_listing.remaining_quantity = saved_listing.total_quantity
                saved_listing.status = Listing.Status.AVAILABLE
                saved_listing.save()
            else:
                current = Listing.objects.select_for_update().get(pk=listing.pk)
                if current.created_by_id != request.user.pk:
                    raise PermissionDenied
                occupied_quantity = current.total_quantity - current.remaining_quantity
                new_total = form.cleaned_data["total_quantity"]
                if new_total < occupied_quantity:
                    form.add_error(
                        "total_quantity",
                        f"Quantity cannot be less than {occupied_quantity} units already reserved or picked up.",
                    )
                else:
                    saved_listing = form.save(commit=False)
                    saved_listing.remaining_quantity = new_total - occupied_quantity
                    saved_listing.status = (
                        Listing.Status.CLAIMED
                        if saved_listing.remaining_quantity == 0
                        else Listing.Status.AVAILABLE
                    )
                    saved_listing.created_by = current.created_by
                    saved_listing.save()

            if not form.errors:
                messages.success(
                    request,
                    "Food listing created." if listing is None else "Food listing updated.",
                )
                return redirect("reservations:my_listings")

    return render(
        request,
        "reservations/object_form.html",
        {
            "form": form,
            "title": "Share food" if listing is None else "Edit food listing",
            "back_url": "reservations:my_listings",
        },
    )


@login_required
def my_listing_delete(request, pk):
    listing = get_object_or_404(
        Listing.objects.filter(created_by=request.user), pk=pk
    )
    if request.method == "POST":
        try:
            listing.delete()
        except ProtectedError:
            messages.error(
                request,
                "This listing has reservation history and cannot be deleted.",
            )
        else:
            messages.success(request, "Food listing deleted.")
        return redirect("reservations:my_listings")

    return render(
        request,
        "reservations/confirm_delete.html",
        {
            "object": listing,
            "kind": "food listing",
            "back_url": "reservations:my_listings",
        },
    )


@staff_required
def recipient_form(request, pk=None):
    recipient = get_object_or_404(Recipient, pk=pk) if pk is not None else None
    form = RecipientForm(request.POST or None, instance=recipient)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(
            request,
            "Recipient saved successfully."
            if recipient is None
            else "Recipient updated successfully.",
        )
        return redirect("reservations:manage")
    return render(
        request,
        "reservations/object_form.html",
        {
            "form": form,
            "title": "Create recipient" if recipient is None else "Edit recipient",
            "back_url": "reservations:manage",
        },
    )


@login_required
def reservation_edit(request, pk):
    reservation = get_object_or_404(reservations_for_user(request.user), pk=pk)
    if reservation.status != Reservation.Status.RESERVED:
        messages.error(request, "Only active reservations can be edited.")
        return redirect("reservations:detail", pk=reservation.pk)
    if reservation.payments.filter(
        status__in=[
            Payment.Status.PENDING,
            Payment.Status.PAID,
            Payment.Status.CASH_DUE,
        ]
    ).exists():
        messages.error(
            request,
            "Resolve the current online payment before editing this reservation.",
        )
        return redirect("reservations:detail", pk=reservation.pk)

    form = ReservationEditForm(
        request.POST or None,
        reservation=reservation,
        user=request.user,
    )
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            current = Reservation.objects.select_for_update().get(pk=reservation.pk)
            if current.status != Reservation.Status.RESERVED:
                form.add_error(None, "Only active reservations can be edited.")
            else:
                old_listing = Listing.objects.select_for_update().get(
                    pk=current.listing_id
                )
                new_listing = form.cleaned_data["listing"]
                new_quantity = form.cleaned_data["quantity_claimed"]
                same_listing = old_listing.pk == new_listing.pk
                if same_listing:
                    max_quantity = old_listing.remaining_quantity + current.quantity_claimed
                    if new_quantity > max_quantity:
                        form.add_error(
                            "quantity_claimed",
                            f"Only {max_quantity} units can be assigned to this reservation.",
                        )
                    else:
                        new_listing = old_listing
                else:
                    new_listing = Listing.objects.select_for_update().get(
                        pk=new_listing.pk
                    )
                    if not new_listing.can_be_reserved:
                        form.add_error("listing", "This listing is not available.")
                    elif new_quantity > new_listing.remaining_quantity:
                        form.add_error(
                            "quantity_claimed",
                            f"Only {new_listing.remaining_quantity} units remain.",
                        )
                if not form.errors:
                    if same_listing:
                        old_listing.remaining_quantity += (
                            current.quantity_claimed - new_quantity
                        )
                        old_listing.status = (
                            Listing.Status.CLAIMED
                            if old_listing.remaining_quantity == 0
                            else Listing.Status.AVAILABLE
                        )
                        old_listing.save(
                            update_fields=["remaining_quantity", "status"]
                        )
                    else:
                        old_listing.remaining_quantity = min(
                            old_listing.total_quantity,
                            old_listing.remaining_quantity + current.quantity_claimed,
                        )
                        if old_listing.remaining_quantity > 0:
                            old_listing.status = Listing.Status.AVAILABLE
                        old_listing.save(
                            update_fields=["remaining_quantity", "status"]
                        )
                        new_listing.remaining_quantity -= new_quantity
                        if new_listing.remaining_quantity == 0:
                            new_listing.status = Listing.Status.CLAIMED
                        new_listing.save(
                            update_fields=["remaining_quantity", "status"]
                        )
                    current.listing = new_listing
                    current.recipient = form.cleaned_data["recipient"]
                    current.quantity_claimed = new_quantity
                    current.unit_price = new_listing.unit_price
                    current.pickup_at = form.cleaned_data["pickup_at"]
                    current.save(
                        update_fields=[
                            "listing",
                            "recipient",
                            "quantity_claimed",
                            "unit_price",
                            "pickup_at",
                        ]
                    )
                    messages.success(request, "Reservation updated successfully.")
                    return redirect("reservations:detail", pk=current.pk)
    return render(
        request,
        "reservations/object_form.html",
        {
            "form": form,
            "title": "Edit reservation",
            "back_url": "reservations:detail",
            "back_pk": reservation.pk,
        },
    )


@staff_required
def delete_object(request, kind, pk):
    model_by_kind = {
        "listing": Listing,
        "recipient": Recipient,
        "reservation": Reservation,
    }
    model = model_by_kind.get(kind)
    if model is None:
        return redirect("reservations:manage")
    obj = get_object_or_404(model, pk=pk)
    if request.method == "POST":
        if kind == "reservation" and obj.status != Reservation.Status.RESERVED:
            messages.error(
                request,
                "Only active reservations can be permanently deleted. History is kept for completed reservations.",
            )
            return redirect("reservations:manage")
        if kind == "reservation" and obj.payments.filter(
            status__in=[Payment.Status.PENDING, Payment.Status.REVIEW]
        ).exclude(method=Payment.Method.CASH_ON_DELIVERY).exists():
            messages.error(
                request,
                "Resolve the pending online payment before deleting this reservation.",
            )
            return redirect("reservations:manage")
        if kind == "reservation" and obj.payments.filter(
            status=Payment.Status.PAID
        ).exists():
            messages.error(
                request,
                "This reservation has a completed payment. Contact the administrator to request a refund before deleting it.",
            )
            return redirect("reservations:manage")
        try:
            if kind == "reservation":
                with transaction.atomic():
                    current = Reservation.objects.select_for_update().get(pk=obj.pk)
                    if current.status != Reservation.Status.RESERVED:
                        messages.error(
                            request,
                            "Only active reservations can be permanently deleted.",
                        )
                        return redirect("reservations:manage")
                    listing = Listing.objects.select_for_update().get(
                        pk=current.listing_id
                    )
                    listing.remaining_quantity = min(
                        listing.total_quantity,
                        listing.remaining_quantity + current.quantity_claimed,
                    )
                    if listing.remaining_quantity > 0:
                        listing.status = Listing.Status.AVAILABLE
                    listing.save(update_fields=["remaining_quantity", "status"])
                    current.delete()
            else:
                obj.delete()
        except ProtectedError:
            messages.error(
                request,
                "This record has reservation history and cannot be deleted.",
            )
            return redirect("reservations:manage")
        messages.success(request, f"{kind.title()} deleted successfully.")
        return redirect("reservations:manage")
    return render(
        request,
        "reservations/confirm_delete.html",
        {
            "object": obj,
            "kind": kind,
            "back_url": "reservations:manage",
        },
    )


@login_required
def payment_start(request, reservation_id):
    reservation = get_object_or_404(
        reservations_for_user(request.user), pk=reservation_id
    )
    if reservation.status != Reservation.Status.RESERVED:
        messages.error(request, "Only active reservations can be paid.")
        return redirect("reservations:detail", pk=reservation.pk)

    amount = reservation.total_price
    if amount <= 0:
        messages.info(request, "This reservation is free; no payment is required.")
        return redirect("reservations:detail", pk=reservation.pk)
    if reservation.payments.filter(status=Payment.Status.PAID).exists():
        return redirect("reservations:detail", pk=reservation.pk)
    pending_payment = reservation.payments.filter(
        status__in=[Payment.Status.PENDING, Payment.Status.REVIEW]
    ).exclude(method=Payment.Method.CASH_ON_DELIVERY).first()
    if pending_payment:
        return redirect("reservations:payment_detail", pk=pending_payment.pk)

    form = PaymentChoiceForm(
        request.POST or None,
        reservation=reservation,
    )
    if request.method == "POST" and form.is_valid():
        method = form.cleaned_data["method"]
        if method == Payment.Method.CASH_ON_DELIVERY:
            payment, _ = Payment.objects.get_or_create(
                reservation=reservation,
                method=method,
                status=Payment.Status.CASH_DUE,
                defaults={
                    "amount": amount,
                    "currency": settings.PAYMENT_CURRENCY,
                },
            )
            messages.success(
                request,
                "Payment on delivery selected. Cash will be recorded at pickup.",
            )
            return redirect("reservations:detail", pk=reservation.pk)

        if method == Payment.Method.MPESA:
            if settings.PAYMENT_CURRENCY != "KES":
                form.add_error(None, "Direct M-Pesa payments require KES.")
            elif amount != amount.to_integral_value():
                form.add_error(
                    None,
                    "M-Pesa requires a whole-KES total. Adjust the listing price or choose Pesapal.",
                )
            else:
                try:
                    normalized_phone = normalize_kenyan_phone(
                        form.cleaned_data["phone_number"]
                    )
                except PaymentGatewayError as exc:
                    form.add_error("phone_number", str(exc))
                else:
                    reservation.recipient.phone_number = f"+{normalized_phone}"
                    reservation.recipient.save(update_fields=["phone_number"])
                    payment = Payment.objects.create(
                        reservation=reservation,
                        method=method,
                        amount=amount,
                        currency=settings.PAYMENT_CURRENCY,
                    )
                    try:
                        start_mpesa_stk(payment, normalized_phone)
                    except (PaymentGatewayError, ImproperlyConfigured) as exc:
                        payment.status = Payment.Status.FAILED
                        payment.save(update_fields=["status", "updated_at"])
                        form.add_error(None, str(exc))
                    else:
                        return redirect(
                            "reservations:payment_detail", pk=payment.pk
                        )
        elif method == Payment.Method.PESAPAL:
            payment = Payment.objects.create(
                reservation=reservation,
                method=method,
                amount=amount,
                currency=settings.PAYMENT_CURRENCY,
            )
            try:
                checkout_url = start_pesapal_checkout(payment)
            except (PaymentGatewayError, ImproperlyConfigured) as exc:
                payment.status = Payment.Status.FAILED
                payment.save(update_fields=["status", "updated_at"])
                form.add_error(None, str(exc))
            else:
                return redirect(checkout_url)

    return render(
        request,
        "reservations/payment_start.html",
        {"reservation": reservation, "amount": amount, "form": form},
    )


@login_required
def payment_detail(request, pk):
    payment = get_object_or_404(
        Payment.objects.select_related(
            "reservation__listing", "reservation__recipient"
        ).filter(reservation__in=reservations_for_user(request.user)),
        pk=pk,
    )
    if request.method == "POST" and payment.status == Payment.Status.PENDING:
        try:
            if payment.method == Payment.Method.MPESA and payment.provider_checkout_id:
                verify_mpesa_stk(payment)
            elif (
                payment.method == Payment.Method.PESAPAL
                and payment.provider_tracking_id
            ):
                pesapal_transaction_status(
                    payment, payment.provider_tracking_id
                )
        except (PaymentGatewayError, ImproperlyConfigured) as exc:
            messages.error(request, str(exc))
        else:
            messages.success(
                request,
                f"Payment status: {payment.get_status_display()}.",
            )
        payment.refresh_from_db()
    return render(
        request,
        "reservations/payment_detail.html",
        {"payment": payment},
    )


def pesapal_return(request, merchant_reference):
    payment = get_object_or_404(
        Payment.objects.select_related("reservation"),
        merchant_reference=merchant_reference,
        method=Payment.Method.PESAPAL,
    )
    tracking_id = request.GET.get("OrderTrackingId", "")
    if tracking_id:
        try:
            pesapal_transaction_status(payment, tracking_id)
        except (PaymentGatewayError, ImproperlyConfigured) as exc:
            messages.error(request, str(exc))
    else:
        messages.info(
            request,
            "Payment is not confirmed yet. Check the status again shortly.",
        )
    return redirect("reservations:payment_detail", pk=payment.pk)


@csrf_exempt
@require_http_methods(["GET", "POST"])
def pesapal_ipn(request):
    expected_secret = settings.PAYMENT_WEBHOOK_SECRET
    provided_secret = request.GET.get("token", "")
    if (
        not expected_secret
        or not secrets.compare_digest(expected_secret, provided_secret)
    ):
        return JsonResponse({"status": 403}, status=403)

    tracking_id = request.GET.get("OrderTrackingId", "")
    merchant_reference = request.GET.get("OrderMerchantReference", "")
    payment = Payment.objects.filter(
        merchant_reference=merchant_reference,
        method=Payment.Method.PESAPAL,
    ).first()
    if not payment or not tracking_id:
        return JsonResponse({"status": 500}, status=500)
    try:
        pesapal_transaction_status(payment, tracking_id)
    except (PaymentGatewayError, ImproperlyConfigured):
        return JsonResponse({"status": 500}, status=500)
    return JsonResponse(
        {
            "orderNotificationType": "IPNCHANGE",
            "orderTrackingId": tracking_id,
            "orderMerchantReference": merchant_reference,
            "status": 200,
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
def mpesa_callback(request):
    try:
        callback = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        return HttpResponse(status=400)
    try:
        stk_callback = callback["Body"]["stkCallback"]
        checkout_id = stk_callback["CheckoutRequestID"]
    except (KeyError, TypeError):
        return HttpResponse(status=400)
    payment = Payment.objects.filter(
        provider_checkout_id=checkout_id,
        method=Payment.Method.MPESA,
    ).first()
    if not payment or not secrets.compare_digest(
        payment.callback_token, request.GET.get("token", "")
    ):
        return HttpResponse(status=403)

    try:
        result_code = int(stk_callback.get("ResultCode"))
    except (TypeError, ValueError):
        return HttpResponse(status=400)
    if result_code != 0:
        payment.status = Payment.Status.FAILED
        payment.save(update_fields=["status", "updated_at"])
        return JsonResponse({"ResultCode": 0, "ResultDesc": "Accepted"})

    metadata_items = (
        stk_callback.get("CallbackMetadata", {}).get("Item", []) or []
    )
    metadata = {
        item.get("Name"): item.get("Value")
        for item in metadata_items
        if isinstance(item, dict)
    }
    callback_amount = metadata.get("Amount")
    if callback_amount is not None:
        try:
            if Decimal(str(callback_amount)).quantize(Decimal("0.01")) != payment.amount:
                payment.status = Payment.Status.REVIEW
                payment.provider_receipt = str(
                    metadata.get("MpesaReceiptNumber", "")
                )[:100]
                payment.save(
                    update_fields=["status", "provider_receipt", "updated_at"]
                )
                return JsonResponse({"ResultCode": 0, "ResultDesc": "Accepted"})
        except InvalidOperation:
            return HttpResponse(status=400)

    try:
        verify_mpesa_stk(payment)
    except (PaymentGatewayError, ImproperlyConfigured):
        return HttpResponse(status=503)
    if payment.status == Payment.Status.PAID:
        payment.provider_receipt = str(
            metadata.get("MpesaReceiptNumber", "")
        )[:100]
        payment.save(update_fields=["provider_receipt", "updated_at"])
    return JsonResponse({"ResultCode": 0, "ResultDesc": "Accepted"})
