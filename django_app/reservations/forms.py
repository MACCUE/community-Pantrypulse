from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.utils import timezone

from .models import Listing, Payment, Recipient, Reservation


class StyledAuthenticationForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"


class RecipientSignUpForm(UserCreationForm):
    email = forms.EmailField(
        widget=forms.EmailInput(
            attrs={"class": "form-control", "autocomplete": "email"}
        )
    )

    class Meta:
        model = get_user_model()
        fields = ("username", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if get_user_model().objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account already uses this email.")
        return email


class ListingForm(forms.ModelForm):
    class Meta:
        model = Listing
        fields = (
            "title",
            "description",
            "category",
            "total_quantity",
            "unit",
            "unit_price",
            "pickup_start",
            "pickup_end",
            "expires_at",
        )
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(
                attrs={"class": "form-control", "rows": 3}
            ),
            "category": forms.TextInput(attrs={"class": "form-control"}),
            "total_quantity": forms.NumberInput(
                attrs={"class": "form-control", "min": "1"}
            ),
            "unit": forms.TextInput(attrs={"class": "form-control"}),
            "unit_price": forms.NumberInput(
                attrs={"class": "form-control", "min": "0", "step": "0.01"}
            ),
            "pickup_start": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={"class": "form-control", "type": "datetime-local"},
            ),
            "pickup_end": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={"class": "form-control", "type": "datetime-local"},
            ),
            "expires_at": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={"class": "form-control", "type": "datetime-local"},
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            for name in ("pickup_start", "pickup_end", "expires_at"):
                value = getattr(self.instance, name)
                if value:
                    self.initial[name] = timezone.localtime(value).strftime(
                        "%Y-%m-%dT%H:%M"
                    )

    def clean(self):
        cleaned_data = super().clean()
        start = cleaned_data.get("pickup_start")
        end = cleaned_data.get("pickup_end")
        expires = cleaned_data.get("expires_at")
        if start and start <= timezone.now():
            self.add_error("pickup_start", "Pickup must start in the future.")
        if start and end and end <= start:
            self.add_error("pickup_end", "Pickup must end after it starts.")
        if end and expires and expires <= end:
            self.add_error("expires_at", "Food must expire after the pickup window.")
        return cleaned_data


class RecipientForm(forms.ModelForm):
    class Meta:
        model = Recipient
        fields = ("name", "email", "phone_number")
        widgets = {
            "name": forms.TextInput(
                attrs={"class": "form-control", "autocomplete": "name"}
            ),
            "email": forms.EmailInput(
                attrs={"class": "form-control", "autocomplete": "email"}
            ),
            "phone_number": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "autocomplete": "tel",
                    "placeholder": "+2547XXXXXXXX",
                }
            ),
        }


class ReservationEditForm(forms.Form):
    listing = forms.ModelChoiceField(
        queryset=Listing.objects.none(),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    recipient = forms.ModelChoiceField(
        queryset=Recipient.objects.all(),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    quantity_claimed = forms.IntegerField(
        min_value=1,
        widget=forms.NumberInput(
            attrs={"class": "form-control", "min": "1", "step": "1"}
        ),
    )
    pickup_at = forms.DateTimeField(
        input_formats=["%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(
            format="%Y-%m-%dT%H:%M",
            attrs={"class": "form-control", "type": "datetime-local"},
        ),
    )

    def __init__(self, *args, reservation, user=None, **kwargs):
        self.reservation = reservation
        super().__init__(*args, **kwargs)
        self.fields["listing"].queryset = Listing.objects.all()
        if user is not None and not user.is_staff:
            self.fields["recipient"].queryset = Recipient.objects.filter(
                email__iexact=user.email
            )
        if not self.is_bound:
            self.initial.update(
                {
                    "listing": reservation.listing_id,
                    "recipient": reservation.recipient_id,
                    "quantity_claimed": reservation.quantity_claimed,
                    "pickup_at": timezone.localtime(reservation.pickup_at).strftime(
                        "%Y-%m-%dT%H:%M"
                    ),
                }
            )

    def clean(self):
        cleaned_data = super().clean()
        pickup_at = cleaned_data.get("pickup_at")
        listing = cleaned_data.get("listing")
        if pickup_at and timezone.is_naive(pickup_at):
            pickup_at = timezone.make_aware(
                pickup_at, timezone.get_current_timezone()
            )
            cleaned_data["pickup_at"] = pickup_at
        if pickup_at and listing:
            if pickup_at < timezone.now():
                self.add_error("pickup_at", "Choose a pickup time in the future.")
            if not listing.pickup_start <= pickup_at <= listing.pickup_end:
                self.add_error(
                    "pickup_at",
                    "Choose a time within the listing's pickup window.",
                )
            if pickup_at >= listing.expires_at:
                self.add_error(
                    "pickup_at", "The listing expires before that pickup time."
                )
        return cleaned_data


class PickupDeskForm(forms.Form):
    reservation = forms.ModelChoiceField(
        queryset=Reservation.objects.none(),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    pickup_code = forms.CharField(
        max_length=6,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "autocomplete": "off",
                "placeholder": "ABC123",
                "pattern": "[A-Fa-f0-9]{6}",
            }
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["reservation"].queryset = Reservation.objects.filter(
            status=Reservation.Status.RESERVED
        ).select_related("listing", "recipient")
        self.fields["reservation"].label_from_instance = (
            lambda item: (
                f"{item.listing.title} · {item.recipient.name} · "
                f"{item.quantity_claimed} {item.listing.unit}"
            )
        )


class ReservationForm(forms.Form):
    recipient_name = forms.CharField(
        max_length=120,
        widget=forms.TextInput(
            attrs={"class": "form-control", "autocomplete": "name"}
        ),
    )
    recipient_email = forms.EmailField(
        widget=forms.EmailInput(
            attrs={"class": "form-control", "autocomplete": "email"}
        )
    )
    recipient_phone = forms.CharField(
        required=False,
        max_length=20,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "autocomplete": "tel",
                "placeholder": "+2547XXXXXXXX",
            }
        ),
    )
    quantity = forms.IntegerField(
        min_value=1,
        widget=forms.NumberInput(
            attrs={"class": "form-control", "min": "1", "step": "1"}
        ),
    )
    pickup_at = forms.DateTimeField(
        input_formats=["%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(
            format="%Y-%m-%dT%H:%M",
            attrs={"class": "form-control", "type": "datetime-local"},
        ),
    )

    def __init__(self, *args, listing, recipient_email=None, **kwargs):
        self.listing = listing
        initial = dict(kwargs.get("initial") or {})
        if recipient_email is not None:
            initial["recipient_email"] = recipient_email
        kwargs["initial"] = initial
        super().__init__(*args, **kwargs)
        self.fields["quantity"].widget.attrs["max"] = listing.remaining_quantity
        self.fields["pickup_at"].initial = timezone.localtime(
            listing.pickup_start
        ).strftime("%Y-%m-%dT%H:%M")
        if recipient_email is not None:
            self.fields["recipient_email"].disabled = True

    def clean_quantity(self):
        quantity = self.cleaned_data["quantity"]
        if quantity > self.listing.remaining_quantity:
            raise forms.ValidationError(
                f"Only {self.listing.remaining_quantity} {self.listing.unit} remain."
            )
        return quantity

    def clean_pickup_at(self):
        pickup_at = self.cleaned_data["pickup_at"]
        if timezone.is_naive(pickup_at):
            pickup_at = timezone.make_aware(pickup_at, timezone.get_current_timezone())
        if pickup_at < timezone.now():
            raise forms.ValidationError("Choose a pickup time in the future.")
        if not self.listing.pickup_start <= pickup_at <= self.listing.pickup_end:
            raise forms.ValidationError(
                "Choose a time within this listing's pickup window."
            )
        if pickup_at >= self.listing.expires_at:
            raise forms.ValidationError("The listing expires before that pickup time.")
        return pickup_at


class PaymentChoiceForm(forms.Form):
    method = forms.ChoiceField(
        choices=Payment.Method.choices,
        widget=forms.RadioSelect(attrs={"class": "form-check-input"}),
    )
    phone_number = forms.CharField(
        required=False,
        max_length=20,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "autocomplete": "tel",
                "placeholder": "+2547XXXXXXXX",
            }
        ),
    )

    def __init__(self, *args, reservation, **kwargs):
        self.reservation = reservation
        super().__init__(*args, **kwargs)
        self.fields["phone_number"].initial = reservation.recipient.phone_number

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("method") == Payment.Method.MPESA:
            phone_number = cleaned_data.get("phone_number", "")
            digits = "".join(character for character in phone_number if character.isdigit())
            valid = (
                len(digits) == 12 and digits.startswith("254")
            ) or (
                len(digits) == 10 and digits.startswith("0")
            ) or (
                len(digits) == 9 and digits[0] in "17"
            )
            if not valid:
                self.add_error(
                    "phone_number",
                    "Enter a Kenyan mobile number, for example 0712345678 or +254712345678.",
                )
        return cleaned_data


class ReservationStatusForm(forms.Form):
    status = forms.ChoiceField(
        choices=[
            (Reservation.Status.PICKED_UP, "Mark picked up"),
            (Reservation.Status.CANCELLED, "Cancel reservation"),
            (Reservation.Status.NO_SHOW, "Mark as no-show"),
        ],
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    pickup_code = forms.CharField(
        required=False,
        max_length=6,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "autocomplete": "off",
                "placeholder": "6-character code",
            }
        ),
    )

    def __init__(self, *args, is_staff=False, **kwargs):
        super().__init__(*args, **kwargs)
        if not is_staff:
            self.fields["status"].choices = [
                (Reservation.Status.CANCELLED, "Cancel reservation"),
            ]
