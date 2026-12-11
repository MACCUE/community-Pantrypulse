# Django deployment guide

## Deployment status

PantryPulse has **not** been deployed to Render. This guide describes the deployment configuration in [`render.yaml`](render.yaml) and the steps to deploy it. It does not represent a live or verified service. There are no production URLs to check yet.

The Render Blueprint defines one Django web service. It does not provision a database automatically: a persistent PostgreSQL database must be created or selected and connected before the service can start. Review current provider plans and costs before provisioning resources.

## Application and assets

The application intended for deployment is the Django project in `django_app/`. Render is configured to build from the repository root, install `django_app/requirements.txt`, collect static files, apply database migrations, and start Gunicorn. Django serves the existing images from `client/public/` using its static files configuration. The separate React/NestJS implementation is not part of this deployment.

## Prepare Render

1. Push the repository to GitHub and create a Render Blueprint from it.
2. Create or select a persistent PostgreSQL database. Set the Django service's `DATABASE_URL` to that database's internal connection URL.
3. Review the generated Django service hostname. Update `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, and `PAYMENT_PUBLIC_BASE_URL` in `render.yaml` if the hostname differs from the configured value.
4. Confirm Render sets `DJANGO_DEBUG=false` and generates `DJANGO_SECRET_KEY` and `PAYMENT_WEBHOOK_SECRET`. Keep payment provider credentials in Render environment secrets, never in Git.
5. Deploy and inspect the build and runtime logs. The configured start command runs migrations before starting Gunicorn.
6. After a successful deployment, use the Render Shell to create a staff account:

   ```sh
   python manage.py createsuperuser
   ```

7. Verify the public site, sign-in, static images, reservation workflow, and staff pickup desk before announcing the deployment.

## Environment settings

The Blueprint supplies the Django production settings and expects `DATABASE_URL` to be configured. For online payments, configure only the provider credentials for approved merchant accounts:

```text
PESAPAL_CONSUMER_KEY
PESAPAL_CONSUMER_SECRET
PESAPAL_IPN_ID
MPESA_CONSUMER_KEY
MPESA_CONSUMER_SECRET
MPESA_SHORTCODE
MPESA_PASSKEY
MPESA_TRANSACTION_TYPE
```

Register the Pesapal IPN only after the public HTTPS URL is final. Test provider callbacks in the deployed environment before accepting real transactions. Cash on delivery does not require online payment credentials.

See [`django_app/README.md`](django_app/README.md) for the application setup, payment configuration, and local checks.
