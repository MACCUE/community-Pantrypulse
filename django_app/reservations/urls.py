from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views
from .forms import StyledAuthenticationForm


app_name = "reservations"

urlpatterns = [
    path("", views.reservation_list, name="home"),
    path(
        "accounts/login/",
        LoginView.as_view(
            template_name="registration/login.html",
            authentication_form=StyledAuthenticationForm,
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path(
        "accounts/logout/",
        LogoutView.as_view(next_page="reservations:home"),
        name="logout",
    ),
    path("accounts/signup/", views.signup, name="signup"),
    path("pickup/", views.pickup_desk, name="pickup"),
    path("manage/", views.manage_data, name="manage"),
    path("my-listings/", views.my_listings, name="my_listings"),
    path("my-listings/new/", views.my_listing_form, name="my_listing_create"),
    path(
        "my-listings/<int:pk>/edit/",
        views.my_listing_form,
        name="my_listing_edit",
    ),
    path(
        "my-listings/<int:pk>/delete/",
        views.my_listing_delete,
        name="my_listing_delete",
    ),
    path("manage/listings/new/", views.listing_form, name="listing_create"),
    path(
        "manage/listings/<int:pk>/edit/",
        views.listing_form,
        name="listing_edit",
    ),
    path(
        "manage/recipients/new/",
        views.recipient_form,
        name="recipient_create",
    ),
    path(
        "manage/recipients/<int:pk>/edit/",
        views.recipient_form,
        name="recipient_edit",
    ),
    path(
        "manage/<str:kind>/<int:pk>/delete/",
        views.delete_object,
        name="delete",
    ),
    path(
        "listings/<int:listing_id>/reserve/",
        views.reservation_create,
        name="create",
    ),
    path(
        "reservations/<int:pk>/edit/",
        views.reservation_edit,
        name="edit",
    ),
    path(
        "reservations/<int:reservation_id>/payment/",
        views.payment_start,
        name="payment_start",
    ),
    path(
        "reservations/<int:pk>/",
        views.reservation_detail,
        name="detail",
    ),
    path(
        "payments/<int:pk>/",
        views.payment_detail,
        name="payment_detail",
    ),
    path(
        "payments/pesapal/return/<str:merchant_reference>/",
        views.pesapal_return,
        name="pesapal_return",
    ),
    path("payments/pesapal/ipn/", views.pesapal_ipn, name="pesapal_ipn"),
    path("payments/mpesa/callback/", views.mpesa_callback, name="mpesa_callback"),
]
