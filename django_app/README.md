# PantryPulse Django App

This is the primary PantryPulse application. It uses Django for accounts, listings, reservations, staff management, pickup operations, and payment workflows. It uses SQLite for local development and serves the existing image assets from `..\client\public\` through Django static files.

## Run on Windows PowerShell

From the repository root (`C:\Users\Ursula\Downloads\pantrypulse-api-main\pantrypulse-api-main`):

```powershell
cd django_app
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo_data
python manage.py createsuperuser
python manage.py runserver
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). Local development uses `db.sqlite3`; PostgreSQL, Node.js, and the separate React/NestJS implementation are not required to run Django.

Visitors can browse listings without an account. Create an account to reserve food, view or cancel your own reservations, and publish food listings. Signed-in users can open **My listings** from the header to add, edit, and delete their own listings. A staff account can also use **Manage** to work with all listings, recipients, reservations, and the pickup desk.

To post food, sign in, click **My listings** in the header, and choose **Add a food listing**. Enter its title, category, quantity, unit, price, pickup start and end, and expiry. The expiry must be later than the pickup end. Save the form; the new listing then appears in the public food list. Use **Edit** or **Delete** from **My listings** to maintain it. Listings with reservation history are protected from deletion.

To run the focused workflow tests:

```powershell
python manage.py test reservations
```

To start over with an empty local database, stop the server and remove only `django_app\db.sqlite3`, then run the migration and seed commands again.

## Workflow

- Reserve a listing with a recipient name, email, quantity, and pickup time.
- The server checks that the chosen pickup time is in the future and inside the listing's pickup window, and checks current stock before creating the reservation.
- Signed-in recipients see only reservations created by their account; their registered email is used for the recipient profile. They can edit or cancel their own active reservations.
- Listing owners use **My listings** in the header to create listings and update or remove their own listings. A listing with reservation history is protected from deletion.
- Staff can review all reservations, permanently delete eligible active reservations, and mark pickups with the reservation code. Only staff can manage recipients, all reservations, and no-shows. Cancelling returns the reserved quantity to the listing. Completed/cancelled/no-show records are retained as history.
- Use **Manage** (staff only) to work across all listings, recipients, and active reservations. Listing edits preserve allocated stock and cannot reduce total stock below reserved/picked-up quantities.
- Listings have a per-unit KES price. A reservation total is the unit price multiplied by its quantity, and the price is snapshotted when the reservation is created.
- Payments support M-Pesa Daraja STK Push, Pesapal-hosted card/available mobile-money checkout, and cash on delivery. Payment records are verified against the provider before an online reservation can be picked up. M-Pesa requires a whole-KES total.
- Three future-dated sample listings are available from the `seed_demo_data` command.

## Configure online payments

The checkout supports Kenya/KES payments through M-Pesa Daraja, Pesapal, and cash on delivery. It defaults to the provider sandbox so local development does not accidentally initiate live charges. Live transactions require an approved merchant account, live credentials, and a deployed public HTTPS callback URL. Never share merchant keys in chat or commit them.

1. Copy the example environment file and fill in the credentials from your merchant accounts:

   ```powershell
   Copy-Item .env.example .env
   ```

   Keep `PAYMENT_ENVIRONMENT=sandbox` while testing. Set `PAYMENT_PUBLIC_BASE_URL` to the app's public HTTPS origin and set a long random `PAYMENT_WEBHOOK_SECRET`. For M-Pesa sandbox STK Push, provide the sandbox Daraja consumer key/secret, shortcode and passkey. `MPESA_TRANSACTION_TYPE` must match that shortcode: `CustomerPayBillOnline` for PayBill or `CustomerBuyGoodsOnline` for a Till. Only set `PAYMENT_ENVIRONMENT=live` after the Safaricom merchant account is approved and live credentials are configured.

2. For Pesapal, register the IPN URL after the public deployment is ready:

   ```powershell
   python manage.py register_pesapal_ipn
   ```

   Copy the printed IPN ID into `PESAPAL_IPN_ID` in `.env`, then restart the app. Register again only if the public callback URL changes.

3. Apply the schema and run the local checks:

   ```powershell
   python manage.py migrate
   python manage.py check
   python manage.py test reservations
   ```

Pesapal handles card entry on its hosted checkout page; card details are never collected by this app. Available payment methods depend on the merchant account. M-Pesa prompts the entered Kenyan phone through STK Push. Cash on delivery is recorded as paid when staff completes pickup with the reservation code. Do not use real charges until you have tested the deployed callbacks and confirmed your merchant setup with each provider.

## Render deployment

**The app has not been deployed to Render yet.** The root `render.yaml` defines a free Render web service. Use a free Neon Postgres project for `DATABASE_URL`; the Render Blueprint will ask for this value. It builds from the repository root so Django can collect images from `client\public\`, turns off debug mode, generates Django and webhook secrets, runs migrations, and starts Gunicorn on Render's assigned port. Local development continues to use SQLite.

1. Create a Neon Free Postgres project and copy its pooled connection string with `sslmode=require`.
2. Create a Render **Blueprint** from the GitHub repository. If Render asks for payment details, cancel and refresh; the Blueprint should contain only the free web service.
3. Enter the Neon URL as `DATABASE_URL` when Render prompts for it. Do not commit the URL to Git.
4. The Blueprint expects the public hostname `community-pantrypulse-django.onrender.com`. Update the allowed host, CSRF origin, and payment callback origin if the service name/domain changes.
5. The free Render service has no dashboard Shell. To create a staff account, set `DATABASE_URL` and `DJANGO_SECRET_KEY` locally to the Render values, then run:

   ```sh
   python manage.py createsuperuser
   ```

   Use that staff account for all-listing, recipient, and pickup management. Signed-in users can manage their own listings through **My listings**. Keep the secret values private.

6. To enable live payments, configure the approved provider credentials as Render environment secrets (`MPESA_CONSUMER_KEY`, `MPESA_CONSUMER_SECRET`, `MPESA_SHORTCODE`, `MPESA_PASSKEY`, and/or `PESAPAL_CONSUMER_KEY`, `PESAPAL_CONSUMER_SECRET`, `PESAPAL_IPN_ID`). Never put merchant credentials in `render.yaml` or Git. Register the live Pesapal IPN only after the deployed HTTPS callback URL is final.

Render's free service sleeps after 15 minutes of inactivity and may take about a minute to wake. Its local filesystem is temporary, so uploaded listing photos can disappear; database records remain in Neon. Neon Free currently includes 1 GB of storage and 100 compute hours monthly. This is suitable for a demo, not production data. The deployed app defaults to sandbox payment mode. Add sandbox credentials as service environment values to test M-Pesa callbacks. The app does not send account verification or password-reset email. Treat recipient email addresses as contact details rather than proof of identity, and arrange a trusted mail provider/verification flow before relying on accounts for high-value or sensitive use.

## Verify every original image

The original assets remain under `client\public\` and are exposed at `/static/<original-filename>` by `STATICFILES_DIRS`. The app uses Django's `{% static %}` template tag; for example, `/static/pantry-hero.png` points to `client\public\pantry-hero.png`.

With the development server running, open each path below in a browser. Each should display the image (not a 404); the PowerShell check verifies successful image responses for every asset in the original folder:

```powershell
Get-ChildItem ..\client\public -File | ForEach-Object {
  $response = Invoke-WebRequest -Uri "http://127.0.0.1:8000/static/$($_.Name)"
  "{0} {1} {2}" -f $response.StatusCode, $response.Headers["Content-Type"], $_.Name
}
```

Asset URLs:

- `/static/beans-legumes.jpg`
- `/static/community-basket.png`
- `/static/community-pantry-shelves.png`
- `/static/community-sharing.jpg`
- `/static/cooking-oil.jpg`
- `/static/food-box.png`
- `/static/foodbite-mark.png`
- `/static/fresh-fish.jpg`
- `/static/fruit-box.svg`
- `/static/grain-flour.jpg`
- `/static/grocery-assortment.jpg`
- `/static/pantry-hero.png`
- `/static/produce-crates.jpg`
- `/static/produce-sharing.svg`
- `/static/vegetable-crate.svg`

The separate React implementation can still use its existing root-relative image paths; the Django app's static URL mapping does not move or alter those files.
