from django.urls import path

from . import views


app_name = "reservations"

urlpatterns = [
    path("", views.reservation_list, name="home"),
    path("pickup/", views.pickup_desk, name="pickup"),
    path("manage/", views.manage_data, name="manage"),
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
