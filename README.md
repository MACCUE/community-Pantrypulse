# PantryPulse

PantryPulse is a food-surplus sharing web application aligned with **UN Sustainable Development Goal 2: Zero Hunger**. It helps donors share available food with recipients, supports quantity-based reservations and verified pickups, and offers online and cash payment options for priced listings.

## Project foundation

The primary application is the Django project in [`django_app/`](./django_app/). Django serves the pages and handles accounts, forms, permissions, reservation workflows, payments, and database access. The site uses Django templates, CSS, and JavaScript; it does not depend on the React or NestJS code elsewhere in this repository.

## Features

- Recipient account registration and sign-in
- Public browsing of available food listings
- Signed-in users can publish and manage their own food listings
- Staff management of all listings, recipients, reservations, and pickup operations
- Manage page with section navigation and quick actions
- Reservations with quantity and pickup-window validation
- Transaction-protected stock updates; cancellations return stock to the listing
- Pickup verification using a reservation code
- Per-unit pricing with reservation price snapshots
- Cash on delivery, M-Pesa Daraja STK Push, and Pesapal hosted checkout support
- Payment status verification before pickup completion for online payments
- Django admin and sample listing data command

Recipient accounts use Django's built-in authentication. The app does not currently send account verification or password-reset email; see the Django guide before relying on email addresses as identity verification.

## Technology

| Area | Technology |
|---|---|
| Web application | Django 5.2, Python |
| Pages and assets | Django templates, CSS, JavaScript, WhiteNoise |
| Database | SQLite for local development; PostgreSQL for production |
| Payment integrations | Safaricom Daraja (M-Pesa sandbox by default), Pesapal |
| Production server | Gunicorn |
| Hosting configuration | Render Blueprint (`render.yaml`) |

## How the main flow works

```text
Recipient browser -> Django views and forms -> Django ORM -> SQLite or PostgreSQL
                                         |-> M-Pesa / Pesapal payment providers
Staff pickup desk ---------------------->|-> reservation and stock updates
```

The `reservations` Django app contains the listing, recipient, reservation, and payment models, their forms and views, templates, migrations, and payment gateway integration. Django's built-in user model provides sign-in; staff-only views control operational management. Reservation creation and status changes use database transactions to keep stock and reservation state consistent.

## Repository layout

```text
django_app/
├── pantrypulse_django/       Django settings, root URLs, and WSGI entry point
├── reservations/             Models, views, forms, payment integrations, and tests
├── templates/                Django-rendered pages
├── static/                   App CSS and JavaScript
├── manage.py
├── requirements.txt
└── README.md                 Detailed setup, payments, and deployment guide
client/public/                Image assets used by the Django app
render.yaml                   Django Render Blueprint configuration
```

The repository also contains an earlier React/NestJS implementation in `client/`, `src/`, and `prisma/`. Those directories are separate from the Django application's runtime and are not required to run Django.

## Run locally

Prerequisites: Python 3.10 or newer. The checked-in Django requirements support Python 3.10+; Render is configured to use Python 3.13.4.

From the repository root, create and activate a virtual environment, then install dependencies and migrate the local SQLite database:

```powershell
py -m venv django_app\.venv
django_app\.venv\Scripts\Activate.ps1
python -m pip install -r django_app\requirements.txt
Copy-Item django_app\.env.example django_app\.env
python django_app\manage.py migrate
python django_app\manage.py seed_demo_data
python django_app\manage.py runserver
```

Open <http://127.0.0.1:8000/>. Create a staff account to manage listings and use the pickup desk:

```powershell
python django_app\manage.py createsuperuser
```

The local `.env` can be used for Django settings. SQLite is selected when `DATABASE_URL` is blank. Do not put real payment credentials in source control.

## Add a food listing

1. Create an account or sign in.
2. Select **My listings** in the header, or choose **Share food** on the home page.
3. Choose **Add a food listing**, fill in the food, quantity, price, pickup window, and expiry, then save. The expiry time must be later than the pickup window.
4. Return to **My listings** to edit the listing or delete it if it has no reservation history.

Staff accounts also have a **Manage** page with tabs for all food listings, recipients, and reservations. Create a staff account locally with `python django_app\manage.py createsuperuser` if you need those staff tools.

## Checks and tests

```powershell
python django_app\manage.py check
python django_app\manage.py test reservations
```

The reservation tests cover inventory updates, pickup code checks, staff management, access, and payment-related workflows. The more detailed commands and payment setup notes are in [`django_app/README.md`](./django_app/README.md).

## Deployment status

**PantryPulse has not been deployed to Render yet.** The repository includes a Render Blueprint in [`render.yaml`](./render.yaml) and setup instructions in [`django_app/README.md`](./django_app/README.md); these describe the planned deployment configuration, not a completed or verified live service. Deployment requires a persistent PostgreSQL database and Django environment settings. Online payments additionally require approved merchant credentials and publicly reachable HTTPS callback URLs.

## SDG alignment

PantryPulse supports **UN Sustainable Development Goal 2: Zero Hunger** by helping communities redirect surplus food to recipients and coordinate pickup. Any impact estimates or sample data should be treated as illustrative unless backed by verified transactions and a documented calculation method.
