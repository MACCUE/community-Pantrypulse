# PantryPulse Django Demo

A focused Django port of PantryPulse's reservations, listings, and recipients. It uses SQLite for local data, includes a pickup desk and payment-method footer design, and serves the original, unchanged image files directly from `..\client\public\` through Django static files.

## Run on Windows PowerShell

From the repository root (`C:\Users\Ursula\Downloads\pantrypulse-api-main\pantrypulse-api-main`):

```powershell
cd django_app
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo_data
python manage.py runserver
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). The demo uses a local `db.sqlite3` and does not require PostgreSQL, Node.js, or the existing API to run.

To run the focused workflow tests:

```powershell
python manage.py test reservations
```

To start over with an empty local demo database, stop the server and remove only `django_app\db.sqlite3`, then run the migration and seed commands again.

## Workflow

- Reserve a listing with a recipient name, email, quantity, and pickup time.
- The server checks that the chosen pickup time is in the future and inside the listing's pickup window, and checks current stock before creating the reservation.
- Review reservations on the home page and open any reservation for its details and pickup code. Active reservations can be edited or permanently deleted; deleting one restores its stock.
- An active reservation can be marked picked up at the pickup desk (with its pickup code), cancelled, or no-show. Cancelling returns the reserved quantity to the listing. Completed/cancelled/no-show records are retained as history.
- Use **Manage data** to create, read, update, and delete listings, recipients, and active reservations. Listings or recipients linked to reservation history cannot be deleted. Listing edits preserve allocated stock and cannot reduce total stock below reserved/picked-up quantities.
- Listings have a per-unit KES price. A reservation total is the unit price multiplied by its quantity, and the price is snapshotted when the reservation is created.
- Payments support M-Pesa Daraja STK Push, Pesapal-hosted card/available mobile-money checkout, and cash on delivery. Payment records are verified against the provider before an online reservation can be picked up. M-Pesa requires a whole-KES total.
- Three future-dated sample listings are available from the `seed_demo_data` command.

## Configure online payments

The checkout code is configured for **live** Kenya/KES payments. Real transactions cannot start until your Pesapal and/or Safaricom merchant account is approved, credentials are set locally, and the app is deployed at a publicly reachable HTTPS URL. Never share merchant keys in chat or commit them.

1. Copy the example environment file and fill in the credentials from your merchant accounts:

   ```powershell
   Copy-Item .env.example .env
   ```

   Set `PAYMENT_PUBLIC_BASE_URL` to the app's public HTTPS origin and set a long random `PAYMENT_WEBHOOK_SECRET`. For M-Pesa, provide the Daraja consumer key/secret, shortcode and passkey. `MPESA_TRANSACTION_TYPE` must match that shortcode: `CustomerPayBillOnline` for PayBill or `CustomerBuyGoodsOnline` for a Till.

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

The management pages are intended for a local demonstration and do not implement user authentication or authorization. Do not expose this development server publicly.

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

The repository's original React app can still use its existing root-relative image paths; the Django app's static URL mapping does not move or alter those files.
