import base64
import logging
import secrets
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode, urlparse
from zoneinfo import ZoneInfo

import requests
from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from django.urls import reverse
from django.utils import timezone

from .models import Payment


logger = logging.getLogger(__name__)


class PaymentGatewayError(Exception):
    pass


def _environment_value(name):
    value = getattr(settings, name, "")
    if not value:
        raise ImproperlyConfigured(f"Configure {name} in django_app/.env.")
    return value


def _api_base(provider):
    environment = settings.PAYMENT_ENVIRONMENT
    if environment not in {"live", "sandbox"}:
        raise ImproperlyConfigured("PAYMENT_ENVIRONMENT must be live or sandbox.")
    if provider == "pesapal":
        return (
            "https://pay.pesapal.com/v3"
            if environment == "live"
            else "https://cybqa.pesapal.com/pesapalv3"
        )
    return (
        "https://api.safaricom.co.ke"
        if environment == "live"
        else "https://sandbox.safaricom.co.ke"
    )


def _public_url(route_name, **kwargs):
    base_url = _environment_value("PAYMENT_PUBLIC_BASE_URL")
    parsed = urlparse(base_url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ImproperlyConfigured(
            "PAYMENT_PUBLIC_BASE_URL must be a public HTTPS URL for payment callbacks."
        )
    return f"{base_url}{reverse(route_name, kwargs=kwargs)}"


def _request_json(method, url, *, headers=None, body=None, params=None, auth=None):
    try:
        response = requests.request(
            method,
            url,
            headers=headers,
            json=body,
            params=params,
            auth=auth,
            timeout=(5, 20),
        )
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        logger.warning("Payment provider request failed: %s", exc.__class__.__name__)
        raise PaymentGatewayError(
            "The payment provider could not be reached. Please try again."
        ) from exc
    except ValueError as exc:
        logger.warning("Payment provider returned invalid JSON.")
        raise PaymentGatewayError(
            "The payment provider returned an invalid response."
        ) from exc
    if not isinstance(payload, dict):
        raise PaymentGatewayError("The payment provider returned an invalid response.")
    return payload


def _pesapal_token():
    cache_key = f"pesapal-token-{settings.PAYMENT_ENVIRONMENT}"
    cached = cache.get(cache_key)
    if cached:
        return cached
    body = {
        "consumer_key": _environment_value("PESAPAL_CONSUMER_KEY"),
        "consumer_secret": _environment_value("PESAPAL_CONSUMER_SECRET"),
    }
    payload = _request_json(
        "POST",
        f"{_api_base('pesapal')}/api/Auth/RequestToken",
        headers={"Accept": "application/json", "Content-Type": "application/json"},
        body=body,
    )
    if not payload.get("token") or payload.get("error"):
        logger.warning("Pesapal authentication was rejected.")
        raise PaymentGatewayError(
            "Pesapal authentication failed. Check the merchant API credentials."
        )
    cache.set(cache_key, payload["token"], timeout=240)
    return payload["token"]


def register_pesapal_ipn():
    webhook_secret = _environment_value("PAYMENT_WEBHOOK_SECRET")
    ipn_url = (
        f"{_public_url('reservations:pesapal_ipn')}?"
        f"{urlencode({'token': webhook_secret})}"
    )
    payload = _request_json(
        "POST",
        f"{_api_base('pesapal')}/api/URLSetup/RegisterIPN",
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {_pesapal_token()}",
        },
        body={"url": ipn_url, "ipn_notification_type": "GET"},
    )
    if payload.get("error") or not payload.get("ipn_id"):
        logger.warning("Pesapal IPN registration failed.")
        raise PaymentGatewayError("Pesapal did not register the IPN callback.")
    return payload["ipn_id"]


def start_pesapal_checkout(payment):
    notification_id = _environment_value("PESAPAL_IPN_ID")
    reservation = payment.reservation
    recipient = reservation.recipient
    parts = recipient.name.split(maxsplit=1)
    callback_url = _public_url(
        "reservations:pesapal_return",
        merchant_reference=payment.merchant_reference,
    )
    payload = _request_json(
        "POST",
        f"{_api_base('pesapal')}/api/Transactions/SubmitOrderRequest",
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {_pesapal_token()}",
        },
        body={
            "id": payment.merchant_reference,
            "currency": payment.currency,
            "amount": float(payment.amount),
            "description": f"PantryPulse {reservation.listing.title}"[:100],
            "callback_url": callback_url,
            "cancellation_url": callback_url,
            "notification_id": notification_id,
            "billing_address": {
                "email_address": recipient.email,
                "phone_number": recipient.phone_number or "",
                "country_code": "KE",
                "first_name": parts[0],
                "last_name": parts[1] if len(parts) > 1 else "",
            },
        },
    )
    redirect_url = payload.get("redirect_url", "")
    parsed = urlparse(redirect_url)
    if (
        payload.get("error")
        or not redirect_url
        or parsed.scheme != "https"
        or parsed.hostname not in {"pay.pesapal.com", "cybqa.pesapal.com"}
    ):
        logger.warning("Pesapal did not return a valid hosted checkout URL.")
        raise PaymentGatewayError(
            "Pesapal could not start checkout. Please try again."
        )
    payment.provider_tracking_id = payload.get("order_tracking_id")
    payment.checkout_url = redirect_url
    payment.save(
        update_fields=["provider_tracking_id", "checkout_url", "updated_at"]
    )
    return redirect_url


def pesapal_transaction_status(payment, tracking_id):
    if (
        not payment.provider_tracking_id
        or not secrets.compare_digest(
            payment.provider_tracking_id, str(tracking_id or "")
        )
    ):
        raise PaymentGatewayError("Payment tracking information did not match.")
    payload = _request_json(
        "GET",
        f"{_api_base('pesapal')}/api/Transactions/GetTransactionStatus",
        headers={
            "Accept": "application/json",
            "Authorization": f"Bearer {_pesapal_token()}",
        },
        params={"orderTrackingId": tracking_id},
    )
    if payload.get("error") or str(payload.get("status", "")) != "200":
        raise PaymentGatewayError("Pesapal could not confirm the transaction.")
    try:
        amount = Decimal(str(payload.get("amount")))
        status_code = int(payload.get("status_code"))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise PaymentGatewayError(
            "Pesapal returned incomplete transaction information."
        ) from exc
    if (
        payload.get("merchant_reference") != payment.merchant_reference
        or payload.get("currency") != payment.currency
        or amount.quantize(Decimal("0.01")) != payment.amount
    ):
        logger.warning("Pesapal transaction details did not match the local order.")
        raise PaymentGatewayError("Payment details did not match the reservation.")
    if status_code == 1:
        payment.status = Payment.Status.PAID
        payment.paid_at = timezone.now()
        payment.provider_receipt = str(payload.get("confirmation_code", ""))[:100]
    elif status_code == 2:
        payment.status = Payment.Status.FAILED
    elif status_code == 3:
        payment.status = Payment.Status.REVERSED
    payment.save(update_fields=["status", "paid_at", "provider_receipt", "updated_at"])
    return payment


def _mpesa_access_token():
    key = _environment_value("MPESA_CONSUMER_KEY")
    secret = _environment_value("MPESA_CONSUMER_SECRET")
    payload = _request_json(
        "GET",
        f"{_api_base('mpesa')}/oauth/v1/generate",
        params={"grant_type": "client_credentials"},
        auth=(key, secret),
    )
    token = payload.get("access_token")
    if not token:
        logger.warning("Daraja authentication was rejected.")
        raise PaymentGatewayError(
            "M-Pesa authentication failed. Check the Daraja API credentials."
        )
    return token


def normalize_kenyan_phone(phone_number):
    digits = "".join(character for character in phone_number if character.isdigit())
    if len(digits) == 10 and digits.startswith(("07", "01")):
        digits = f"254{digits[1:]}"
    elif len(digits) == 9 and digits[0] in "17":
        digits = f"254{digits}"
    if len(digits) != 12 or not digits.startswith("254"):
        raise PaymentGatewayError("Enter a valid Kenyan mobile number.")
    return digits


def _daraja_timestamp():
    return timezone.now().astimezone(ZoneInfo("Africa/Nairobi")).strftime(
        "%Y%m%d%H%M%S"
    )


def _daraja_password(timestamp):
    shortcode = _environment_value("MPESA_SHORTCODE")
    passkey = _environment_value("MPESA_PASSKEY")
    value = f"{shortcode}{passkey}{timestamp}".encode("utf-8")
    return base64.b64encode(value).decode("ascii")


def start_mpesa_stk(payment, phone_number):
    phone = normalize_kenyan_phone(phone_number)
    timestamp = _daraja_timestamp()
    shortcode = _environment_value("MPESA_SHORTCODE")
    callback_url = (
        f"{_public_url('reservations:mpesa_callback')}?"
        f"{urlencode({'token': payment.callback_token})}"
    )
    try:
        amount = int(payment.amount)
    except (ValueError, TypeError, OverflowError) as exc:
        raise PaymentGatewayError("M-Pesa requires an amount in whole KES.") from exc
    if Decimal(amount) != payment.amount:
        raise PaymentGatewayError(
            "M-Pesa requires an amount in whole KES. Adjust the listing price."
        )
    payload = _request_json(
        "POST",
        f"{_api_base('mpesa')}/mpesa/stkpush/v1/processrequest",
        headers={
            "Authorization": f"Bearer {_mpesa_access_token()}",
            "Content-Type": "application/json",
        },
        body={
            "BusinessShortCode": shortcode,
            "Password": _daraja_password(timestamp),
            "Timestamp": timestamp,
            "TransactionType": _environment_value("MPESA_TRANSACTION_TYPE"),
            "Amount": amount,
            "PartyA": phone,
            "PartyB": shortcode,
            "PhoneNumber": phone,
            "CallBackURL": callback_url,
            "AccountReference": payment.merchant_reference[:12],
            "TransactionDesc": "Food pickup",
        },
    )
    if str(payload.get("ResponseCode")) != "0" or not payload.get(
        "CheckoutRequestID"
    ):
        logger.warning("Daraja did not accept the STK push request.")
        raise PaymentGatewayError(
            payload.get("CustomerMessage")
            or "M-Pesa could not start the payment prompt."
        )
    payment.provider_checkout_id = payload["CheckoutRequestID"]
    payment.provider_tracking_id = payload.get("MerchantRequestID")
    payment.save(
        update_fields=[
            "provider_checkout_id",
            "provider_tracking_id",
            "updated_at",
        ]
    )
    return payment


def verify_mpesa_stk(payment):
    shortcode = _environment_value("MPESA_SHORTCODE")
    timestamp = _daraja_timestamp()
    payload = _request_json(
        "POST",
        f"{_api_base('mpesa')}/mpesa/stkpushquery/v1/query",
        headers={
            "Authorization": f"Bearer {_mpesa_access_token()}",
            "Content-Type": "application/json",
        },
        body={
            "BusinessShortCode": shortcode,
            "Password": _daraja_password(timestamp),
            "Timestamp": timestamp,
            "CheckoutRequestID": payment.provider_checkout_id,
        },
    )
    if str(payload.get("ResultCode")) == "0":
        payment.status = Payment.Status.PAID
        payment.paid_at = timezone.now()
    else:
        payment.status = Payment.Status.FAILED
    payment.save(update_fields=["status", "paid_at", "updated_at"])
    return payment
