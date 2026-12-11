from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Listing, Payment, Recipient, Reservation
from .payment_gateways import start_mpesa_stk, verify_mpesa_stk


@override_settings(
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"]
)
class ReservationWorkflowTests(TestCase):
    def setUp(self):
        self.staff_user = get_user_model().objects.create_user(
            username="staff",
            email="staff@example.com",
            password="SecureTestPassword123!",
            is_staff=True,
        )
        self.client.force_login(self.staff_user)
        now = timezone.now()
        self.listing = Listing.objects.create(
            title="Apples",
            description="Fresh apples",
            category="Produce",
            total_quantity=4,
            remaining_quantity=4,
            unit="bags",
            pickup_start=now + timedelta(hours=1),
            pickup_end=now + timedelta(hours=4),
            expires_at=now + timedelta(days=2),
        )
        self.create_url = reverse(
            "reservations:create", kwargs={"listing_id": self.listing.pk}
        )
        self.pickup_value = timezone.localtime(
            self.listing.pickup_start + timedelta(minutes=30)
        ).strftime("%Y-%m-%dT%H:%M")
        self.form_data = {
            "recipient_name": "Avery Example",
            "recipient_email": "avery@example.com",
            "quantity": "2",
            "pickup_at": self.pickup_value,
        }
        self.recipient = Recipient.objects.create(
            name="Avery Example", email="avery@example.com"
        )

    def listing_form_data(self, title="Apples", total_quantity="4"):
        return {
            "title": title,
            "description": "Fresh local produce",
            "category": "Produce",
            "total_quantity": total_quantity,
            "unit": "bags",
            "unit_price": "10.00",
            "pickup_start": timezone.localtime(
                self.listing.pickup_start
            ).strftime("%Y-%m-%dT%H:%M"),
            "pickup_end": timezone.localtime(self.listing.pickup_end).strftime(
                "%Y-%m-%dT%H:%M"
            ),
            "expires_at": timezone.localtime(self.listing.expires_at).strftime(
                "%Y-%m-%dT%H:%M"
            ),
        }

    def test_manage_page_lists_all_crud_sections(self):
        response = self.client.get(reverse("reservations:manage"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Food listings")
        self.assertContains(response, "Recipients")
        self.assertContains(response, "Reservations")

    def test_homepage_contains_welcome_splash(self):
        response = self.client.get(reverse("reservations:home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="welcomeModal"')
        self.assertContains(response, "Welcome to PantryPulse")
        self.assertContains(response, "Explore available food")

    def test_create_reservation_decrements_inventory_and_shows_details(self):
        response = self.client.post(self.create_url, self.form_data)

        reservation = Reservation.objects.get()
        self.assertRedirects(
            response,
            reverse("reservations:detail", kwargs={"pk": reservation.pk}),
        )
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.remaining_quantity, 2)
        self.assertEqual(reservation.status, Reservation.Status.RESERVED)
        self.assertEqual(len(reservation.pickup_code), 6)

    def test_rejects_pickup_time_outside_listing_window(self):
        self.form_data["pickup_at"] = timezone.localtime(
            self.listing.pickup_end + timedelta(hours=1)
        ).strftime("%Y-%m-%dT%H:%M")

        response = self.client.post(self.create_url, self.form_data)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "within this listing&#x27;s pickup window")
        self.assertFalse(Reservation.objects.exists())

    def test_rejects_quantity_above_remaining_stock(self):
        self.form_data["quantity"] = "5"

        response = self.client.post(self.create_url, self.form_data)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Reservation.objects.exists())

    def test_cancelling_reservation_restores_inventory(self):
        reservation = Reservation.objects.create(
            listing=self.listing,
            recipient=self.recipient,
            quantity_claimed=2,
            pickup_at=self.listing.pickup_start,
        )
        self.listing.remaining_quantity = 2
        self.listing.save(update_fields=["remaining_quantity"])

        response = self.client.post(
            reverse("reservations:detail", kwargs={"pk": reservation.pk}),
            {"status": Reservation.Status.CANCELLED},
        )

        reservation.refresh_from_db()
        self.listing.refresh_from_db()
        self.assertRedirects(
            response,
            reverse("reservations:detail", kwargs={"pk": reservation.pk}),
        )
        self.assertEqual(reservation.status, Reservation.Status.CANCELLED)
        self.assertEqual(self.listing.remaining_quantity, 4)

    def test_picking_up_requires_the_reservation_code(self):
        reservation = Reservation.objects.create(
            listing=self.listing,
            recipient=self.recipient,
            quantity_claimed=1,
            pickup_at=self.listing.pickup_start,
        )
        url = reverse("reservations:detail", kwargs={"pk": reservation.pk})

        response = self.client.post(
            url,
            {"status": Reservation.Status.PICKED_UP, "pickup_code": "wrong1"},
        )

        self.assertEqual(response.status_code, 200)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.RESERVED)
        self.assertContains(response, "Enter the correct pickup code.")

    def test_valid_pickup_code_completes_reservation(self):
        reservation = Reservation.objects.create(
            listing=self.listing,
            recipient=self.recipient,
            quantity_claimed=1,
            pickup_at=self.listing.pickup_start,
        )

        response = self.client.post(
            reverse("reservations:detail", kwargs={"pk": reservation.pk}),
            {
                "status": Reservation.Status.PICKED_UP,
                "pickup_code": reservation.pickup_code.lower(),
            },
        )

        reservation.refresh_from_db()
        self.assertRedirects(
            response,
            reverse("reservations:detail", kwargs={"pk": reservation.pk}),
        )
        self.assertEqual(reservation.status, Reservation.Status.PICKED_UP)
        self.assertIsNotNone(reservation.completed_at)

    def test_listing_create_edit_and_delete(self):
        create_response = self.client.post(
            reverse("reservations:listing_create"),
            self.listing_form_data(title="New listing", total_quantity="8"),
        )
        listing = Listing.objects.get(title="New listing")
        self.assertRedirects(create_response, reverse("reservations:manage"))
        self.assertEqual(listing.remaining_quantity, 8)

        edit_response = self.client.post(
            reverse("reservations:listing_edit", kwargs={"pk": listing.pk}),
            self.listing_form_data(title="Updated listing", total_quantity="10"),
        )
        listing.refresh_from_db()
        self.assertRedirects(edit_response, reverse("reservations:manage"))
        self.assertEqual(listing.title, "Updated listing")
        self.assertEqual(listing.remaining_quantity, 10)

        delete_response = self.client.post(
            reverse(
                "reservations:delete",
                kwargs={"kind": "listing", "pk": listing.pk},
            )
        )
        self.assertRedirects(delete_response, reverse("reservations:manage"))
        self.assertFalse(Listing.objects.filter(pk=listing.pk).exists())

    def test_listing_edit_cannot_reduce_stock_below_allocated_quantity(self):
        self.listing.remaining_quantity = 2
        self.listing.save(update_fields=["remaining_quantity"])

        response = self.client.post(
            reverse(
                "reservations:listing_edit",
                kwargs={"pk": self.listing.pk},
            ),
            self.listing_form_data(total_quantity="1"),
        )

        self.assertEqual(response.status_code, 200)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.total_quantity, 4)
        self.assertContains(response, "Quantity cannot be less than 2 units")

    def test_recipient_create_edit_and_delete(self):
        create_response = self.client.post(
            reverse("reservations:recipient_create"),
            {"name": "New Recipient", "email": "new@example.com"},
        )
        recipient = Recipient.objects.get(email="new@example.com")
        self.assertRedirects(create_response, reverse("reservations:manage"))

        edit_response = self.client.post(
            reverse("reservations:recipient_edit", kwargs={"pk": recipient.pk}),
            {"name": "Updated Recipient", "email": "updated@example.com"},
        )
        recipient.refresh_from_db()
        self.assertRedirects(edit_response, reverse("reservations:manage"))
        self.assertEqual(recipient.name, "Updated Recipient")

        delete_response = self.client.post(
            reverse(
                "reservations:delete",
                kwargs={"kind": "recipient", "pk": recipient.pk},
            )
        )
        self.assertRedirects(delete_response, reverse("reservations:manage"))
        self.assertFalse(Recipient.objects.filter(pk=recipient.pk).exists())

    def test_related_listing_and_recipient_cannot_be_deleted(self):
        reservation = Reservation.objects.create(
            listing=self.listing,
            recipient=self.recipient,
            quantity_claimed=1,
            pickup_at=self.listing.pickup_start,
        )
        for kind, pk in (
            ("listing", self.listing.pk),
            ("recipient", self.recipient.pk),
        ):
            response = self.client.post(
                reverse("reservations:delete", kwargs={"kind": kind, "pk": pk}),
                follow=True,
            )
            self.assertContains(
                response,
                "reservation history and cannot be deleted",
            )
        self.assertTrue(Reservation.objects.filter(pk=reservation.pk).exists())

    def test_edit_reservation_updates_stock_and_fields(self):
        reservation = Reservation.objects.create(
            listing=self.listing,
            recipient=self.recipient,
            quantity_claimed=2,
            pickup_at=self.listing.pickup_start + timedelta(minutes=30),
        )
        self.listing.remaining_quantity = 2
        self.listing.save(update_fields=["remaining_quantity"])
        new_pickup = timezone.localtime(
            self.listing.pickup_start + timedelta(hours=1)
        ).strftime("%Y-%m-%dT%H:%M")

        response = self.client.post(
            reverse("reservations:edit", kwargs={"pk": reservation.pk}),
            {
                "listing": self.listing.pk,
                "recipient": self.recipient.pk,
                "quantity_claimed": "1",
                "pickup_at": new_pickup,
            },
        )

        reservation.refresh_from_db()
        self.listing.refresh_from_db()
        self.assertRedirects(
            response,
            reverse("reservations:detail", kwargs={"pk": reservation.pk}),
        )
        self.assertEqual(reservation.quantity_claimed, 1)
        self.assertEqual(self.listing.remaining_quantity, 3)

    def test_deleting_active_reservation_restores_stock(self):
        reservation = Reservation.objects.create(
            listing=self.listing,
            recipient=self.recipient,
            quantity_claimed=2,
            pickup_at=self.listing.pickup_start,
        )
        self.listing.remaining_quantity = 2
        self.listing.save(update_fields=["remaining_quantity"])

        response = self.client.post(
            reverse(
                "reservations:delete",
                kwargs={"kind": "reservation", "pk": reservation.pk},
            )
        )

        self.assertRedirects(response, reverse("reservations:manage"))
        self.assertFalse(Reservation.objects.filter(pk=reservation.pk).exists())
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.remaining_quantity, 4)

    def test_pickup_desk_completes_with_valid_code(self):
        reservation = Reservation.objects.create(
            listing=self.listing,
            recipient=self.recipient,
            quantity_claimed=1,
            pickup_at=self.listing.pickup_start,
        )

        response = self.client.post(
            reverse("reservations:pickup"),
            {
                "reservation": reservation.pk,
                "pickup_code": reservation.pickup_code.lower(),
            },
        )

        self.assertRedirects(response, reverse("reservations:home"))
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.PICKED_UP)

    def test_paid_reservation_cannot_be_cancelled_without_refund(self):
        self.listing.unit_price = Decimal("12.50")
        self.listing.save(update_fields=["unit_price"])
        reservation = Reservation.objects.create(
            listing=self.listing,
            recipient=self.recipient,
            quantity_claimed=1,
            unit_price=self.listing.unit_price,
            pickup_at=self.listing.pickup_start,
        )
        Payment.objects.create(
            reservation=reservation,
            method=Payment.Method.PESAPAL,
            status=Payment.Status.PAID,
            amount=reservation.total_price,
        )

        response = self.client.post(
            reverse("reservations:detail", kwargs={"pk": reservation.pk}),
            {"status": Reservation.Status.CANCELLED, "pickup_code": ""},
        )

        self.assertEqual(response.status_code, 200)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.RESERVED)
        self.assertContains(response, "request a refund before cancelling")

    def test_cash_on_delivery_is_recorded_when_pickup_is_completed(self):
        self.listing.unit_price = Decimal("25.00")
        self.listing.save(update_fields=["unit_price"])
        reservation = Reservation.objects.create(
            listing=self.listing,
            recipient=self.recipient,
            quantity_claimed=2,
            unit_price=self.listing.unit_price,
            pickup_at=self.listing.pickup_start,
        )
        payment = Payment.objects.create(
            reservation=reservation,
            method=Payment.Method.CASH_ON_DELIVERY,
            status=Payment.Status.CASH_DUE,
            amount=reservation.total_price,
        )

        response = self.client.post(
            reverse("reservations:pickup"),
            {
                "reservation": reservation.pk,
                "pickup_code": reservation.pickup_code,
            },
        )

        self.assertRedirects(response, reverse("reservations:home"))
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.PAID)

    def test_payment_checkout_requires_gateway_configuration(self):
        self.listing.unit_price = Decimal("10.00")
        self.listing.save(update_fields=["unit_price"])
        reservation = Reservation.objects.create(
            listing=self.listing,
            recipient=self.recipient,
            quantity_claimed=1,
            unit_price=self.listing.unit_price,
            pickup_at=self.listing.pickup_start,
        )

        response = self.client.post(
            reverse(
                "reservations:payment_start",
                kwargs={"reservation_id": reservation.pk},
            ),
            {"method": Payment.Method.PESAPAL, "phone_number": ""},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "PESAPAL_IPN_ID")
        payment = Payment.objects.get(reservation=reservation)
        self.assertEqual(payment.status, Payment.Status.FAILED)

    def test_selecting_cash_on_delivery_creates_cash_due_payment(self):
        self.listing.unit_price = Decimal("10.00")
        self.listing.save(update_fields=["unit_price"])
        reservation = Reservation.objects.create(
            listing=self.listing,
            recipient=self.recipient,
            quantity_claimed=1,
            unit_price=self.listing.unit_price,
            pickup_at=self.listing.pickup_start,
        )

        response = self.client.post(
            reverse(
                "reservations:payment_start",
                kwargs={"reservation_id": reservation.pk},
            ),
            {"method": Payment.Method.CASH_ON_DELIVERY},
        )

        payment = Payment.objects.get(reservation=reservation)
        self.assertRedirects(
            response,
            reverse("reservations:detail", kwargs={"pk": reservation.pk}),
        )
        self.assertEqual(payment.status, Payment.Status.CASH_DUE)
        self.assertEqual(payment.amount, Decimal("10.00"))

    def test_mpesa_rejects_fractional_kes_total_before_creating_payment(self):
        self.listing.unit_price = Decimal("10.50")
        self.listing.save(update_fields=["unit_price"])
        reservation = Reservation.objects.create(
            listing=self.listing,
            recipient=self.recipient,
            quantity_claimed=1,
            unit_price=self.listing.unit_price,
            pickup_at=self.listing.pickup_start,
        )

        response = self.client.post(
            reverse(
                "reservations:payment_start",
                kwargs={"reservation_id": reservation.pk},
            ),
            {
                "method": Payment.Method.MPESA,
                "phone_number": "0712345678",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "M-Pesa requires a whole-KES total")
        self.assertFalse(Payment.objects.filter(reservation=reservation).exists())

    @override_settings(
        PAYMENT_ENVIRONMENT="sandbox",
        PAYMENT_PUBLIC_BASE_URL="https://payments.example",
        MPESA_SHORTCODE="123456",
        MPESA_PASSKEY="sandbox-passkey",
        MPESA_TRANSACTION_TYPE="CustomerBuyGoodsOnline",
    )
    def test_mpesa_stk_sends_configured_transaction_and_saves_checkout_id(self):
        reservation = Reservation.objects.create(
            listing=self.listing,
            recipient=self.recipient,
            quantity_claimed=1,
            unit_price=Decimal("10.00"),
            pickup_at=self.listing.pickup_start,
        )
        payment = Payment.objects.create(
            reservation=reservation,
            method=Payment.Method.MPESA,
            amount=reservation.total_price,
        )

        with (
            patch(
                "reservations.payment_gateways._mpesa_access_token",
                return_value="sandbox-token",
            ),
            patch(
                "reservations.payment_gateways._daraja_timestamp",
                return_value="20261211120000",
            ),
            patch(
                "reservations.payment_gateways._public_url",
                return_value="https://payments.example/payments/mpesa/callback/",
            ),
            patch(
                "reservations.payment_gateways._request_json",
                return_value={
                    "ResponseCode": "0",
                    "CheckoutRequestID": "ws_CO_test",
                    "MerchantRequestID": "merchant_test",
                },
            ) as request_json,
        ):
            start_mpesa_stk(payment, "0712345678")

        body = request_json.call_args.kwargs["body"]
        payment.refresh_from_db()
        self.assertEqual(body["TransactionType"], "CustomerBuyGoodsOnline")
        self.assertEqual(body["PhoneNumber"], "254712345678")
        self.assertEqual(payment.provider_checkout_id, "ws_CO_test")

    @override_settings(
        PAYMENT_ENVIRONMENT="sandbox",
        MPESA_SHORTCODE="123456",
        MPESA_PASSKEY="sandbox-passkey",
        MPESA_CONSUMER_KEY="sandbox-key",
        MPESA_CONSUMER_SECRET="sandbox-secret",
    )
    def test_mpesa_status_query_marks_confirmed_payment_paid(self):
        reservation = Reservation.objects.create(
            listing=self.listing,
            recipient=self.recipient,
            quantity_claimed=1,
            unit_price=Decimal("10.00"),
            pickup_at=self.listing.pickup_start,
        )
        payment = Payment.objects.create(
            reservation=reservation,
            method=Payment.Method.MPESA,
            amount=reservation.total_price,
            provider_checkout_id="ws_CO_test",
        )

        with (
            patch(
                "reservations.payment_gateways._mpesa_access_token",
                return_value="sandbox-token",
            ),
            patch(
                "reservations.payment_gateways._daraja_timestamp",
                return_value="20261211120000",
            ),
            patch(
                "reservations.payment_gateways._request_json",
                return_value={"ResultCode": "0"},
            ),
        ):
            verify_mpesa_stk(payment)

        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.PAID)
        self.assertIsNotNone(payment.paid_at)

    def test_payment_creation_uses_quantity_times_unit_price(self):
        self.listing.unit_price = Decimal("12.50")
        self.listing.save(update_fields=["unit_price"])
        response = self.client.post(self.create_url, self.form_data)

        reservation = Reservation.objects.get()
        self.assertEqual(reservation.unit_price, Decimal("12.50"))
        self.assertEqual(reservation.total_price, Decimal("25.00"))
        self.assertRedirects(
            response,
            reverse(
                "reservations:payment_start",
                kwargs={"reservation_id": reservation.pk},
            ),
        )

    def test_public_signup_creates_authenticated_account_and_logout_works(self):
        self.client.logout()

        self.assertEqual(
            self.client.get(reverse("reservations:login")).status_code, 200
        )
        response = self.client.post(
            reverse("reservations:signup"),
            {
                "username": "recipient",
                "email": "recipient@example.com",
                "password1": "StrongPassword!123",
                "password2": "StrongPassword!123",
            },
        )

        self.assertRedirects(response, reverse("reservations:home"))
        user = get_user_model().objects.get(username="recipient")
        self.assertEqual(self.client.session.get("_auth_user_id"), str(user.pk))
        logout_response = self.client.post(reverse("reservations:logout"))
        self.assertRedirects(logout_response, reverse("reservations:home"))
        self.assertNotIn("_auth_user_id", self.client.session)
        login_response = self.client.post(
            reverse("reservations:login"),
            {
                "username": "recipient",
                "password": "StrongPassword!123",
            },
        )
        self.assertRedirects(login_response, reverse("reservations:home"))
        self.assertEqual(self.client.session.get("_auth_user_id"), str(user.pk))

    def test_anonymous_users_can_browse_but_must_sign_in_to_reserve(self):
        self.client.logout()

        home_response = self.client.get(reverse("reservations:home"))
        reserve_response = self.client.get(self.create_url)

        self.assertEqual(home_response.status_code, 200)
        self.assertEqual(reserve_response.status_code, 302)
        self.assertIn(reverse("reservations:login"), reserve_response.url)

    def test_reservation_uses_account_email_and_records_its_owner(self):
        user = get_user_model().objects.create_user(
            username="avery",
            email="avery@example.com",
            password="SecureTestPassword123!",
        )
        self.client.force_login(user)
        submitted_data = {
            **self.form_data,
            "recipient_email": "someone-elses@example.com",
        }

        response = self.client.post(self.create_url, submitted_data)

        reservation = Reservation.objects.get()
        self.assertRedirects(
            response,
            reverse("reservations:detail", kwargs={"pk": reservation.pk}),
        )
        self.assertEqual(reservation.created_by, user)
        self.assertEqual(reservation.recipient.email, user.email)

    def test_users_only_see_and_manage_their_own_reservations_and_payments(self):
        owner = get_user_model().objects.create_user(
            username="owner",
            email="owner@example.com",
            password="SecureTestPassword123!",
        )
        other_user = get_user_model().objects.create_user(
            username="other",
            email="other@example.com",
            password="SecureTestPassword123!",
        )
        own_recipient = Recipient.objects.create(
            name="Owner Recipient", email="owner@example.com"
        )
        other_recipient = Recipient.objects.create(
            name="Private Other Recipient", email="other@example.com"
        )
        own_reservation = Reservation.objects.create(
            listing=self.listing,
            recipient=own_recipient,
            created_by=owner,
            quantity_claimed=1,
            pickup_at=self.listing.pickup_start,
        )
        other_reservation = Reservation.objects.create(
            listing=self.listing,
            recipient=other_recipient,
            created_by=other_user,
            quantity_claimed=1,
            pickup_at=self.listing.pickup_start,
        )
        other_payment = Payment.objects.create(
            reservation=other_reservation,
            method=Payment.Method.MPESA,
            amount=Decimal("10.00"),
        )
        self.client.force_login(owner)

        home_response = self.client.get(reverse("reservations:home"))
        own_response = self.client.get(
            reverse("reservations:detail", kwargs={"pk": own_reservation.pk})
        )
        other_response = self.client.get(
            reverse("reservations:detail", kwargs={"pk": other_reservation.pk})
        )
        payment_response = self.client.get(
            reverse(
                "reservations:payment_detail", kwargs={"pk": other_payment.pk}
            )
        )

        self.assertEqual(list(home_response.context["reservations"]), [own_reservation])
        self.assertNotContains(home_response, "Private Other Recipient")
        self.assertEqual(own_response.status_code, 200)
        self.assertEqual(other_response.status_code, 404)
        self.assertEqual(payment_response.status_code, 404)
        self.client.force_login(self.staff_user)
        staff_home_response = self.client.get(reverse("reservations:home"))
        self.assertEqual(
            set(staff_home_response.context["reservations"]),
            {own_reservation, other_reservation},
        )

    def test_regular_user_cannot_access_staff_management_or_pickup(self):
        user = get_user_model().objects.create_user(
            username="recipient",
            email="recipient@example.com",
            password="SecureTestPassword123!",
        )
        self.client.force_login(user)

        self.assertEqual(
            self.client.get(reverse("reservations:manage")).status_code, 403
        )
        self.assertEqual(
            self.client.get(reverse("reservations:listing_create")).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse("reservations:pickup")).status_code, 403
        )

    def test_regular_user_can_cancel_own_reservation_but_cannot_complete_pickup(self):
        user = get_user_model().objects.create_user(
            username="recipient",
            email="recipient@example.com",
            password="SecureTestPassword123!",
        )
        recipient = Recipient.objects.create(
            name="Recipient", email=user.email
        )
        reservation = Reservation.objects.create(
            listing=self.listing,
            recipient=recipient,
            created_by=user,
            quantity_claimed=1,
            pickup_at=self.listing.pickup_start,
        )
        self.client.force_login(user)
        detail_url = reverse("reservations:detail", kwargs={"pk": reservation.pk})

        denied_response = self.client.post(
            detail_url,
            {"status": Reservation.Status.PICKED_UP, "pickup_code": reservation.pickup_code},
        )
        reservation.refresh_from_db()
        self.assertEqual(denied_response.status_code, 200)
        self.assertEqual(reservation.status, Reservation.Status.RESERVED)

        cancel_response = self.client.post(
            detail_url,
            {"status": Reservation.Status.CANCELLED},
        )
        reservation.refresh_from_db()
        self.assertRedirects(cancel_response, detail_url)
        self.assertEqual(reservation.status, Reservation.Status.CANCELLED)

    def test_reservation_owner_cannot_reassign_it_to_another_recipient(self):
        user = get_user_model().objects.create_user(
            username="recipient",
            email="recipient@example.com",
            password="SecureTestPassword123!",
        )
        recipient = Recipient.objects.create(
            name="Recipient", email=user.email
        )
        other_recipient = Recipient.objects.create(
            name="Other Recipient", email="other@example.com"
        )
        reservation = Reservation.objects.create(
            listing=self.listing,
            recipient=recipient,
            created_by=user,
            quantity_claimed=1,
            pickup_at=self.listing.pickup_start,
        )
        self.client.force_login(user)
        response = self.client.post(
            reverse("reservations:edit", kwargs={"pk": reservation.pk}),
            {
                "listing": self.listing.pk,
                "recipient": other_recipient.pk,
                "quantity_claimed": 1,
                "pickup_at": self.pickup_value,
            },
        )

        reservation.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(reservation.recipient, recipient)
