from django.contrib import admin

from .models import Listing, Recipient, Reservation


admin.site.register([Listing, Recipient, Reservation])
