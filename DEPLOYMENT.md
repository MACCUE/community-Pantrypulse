# Django deployment guide

## Deployment status

PantryPulse has not been deployed to Render yet. The root [`render.yaml`](render.yaml) defines a free Render web service for the Django app. The database is a separate free Neon Postgres project so the Blueprint does not request paid Render instances or a payment card.

## Resources and cost

This setup is intended for a demo and has no monthly charge within the providers' free limits. Render's free web service sleeps after 15 minutes without traffic and can take about a minute to wake. Its filesystem is temporary, so uploaded listing photos are not durable. Neon Free currently includes 1 GB of database storage and 100 compute hours per month; the database can pause while idle. Check both providers' current limits before relying on the app for real users. Render's own free Postgres expires after 30 days, so this setup uses Neon instead.

## Create the Blueprint

1. Create a free Neon account at [neon.com](https://neon.com/) (the Free plan currently requires no card), then create a Postgres project. Copy its **pooled** connection string from the Neon dashboard. Keep it private.
2. In Render, choose **New + → Blueprint**, connect `MACCUE/community-Pantrypulse`, and select `main`. If the payment dialog is still open, cancel it, refresh the Blueprint page, and confirm the only resource is a Free web service.
3. When asked for `DATABASE_URL`, paste the Neon connection string. Keep the `sslmode=require` part and do not commit the URL to Git.
4. Create the Blueprint and wait for the first build. It generates Django and webhook secrets, collects static files, applies migrations, and starts Gunicorn on Render's assigned port.
5. Wait for the service health check at `/` to pass. The initial site URL is `https://community-pantrypulse-django.onrender.com`.
6. A free Render web service has no dashboard shell. Create the initial staff account with a one-off Django management command in a local shell configured with the same Neon `DATABASE_URL` and Render `DJANGO_SECRET_KEY`.

   For local command access, set `DATABASE_URL` and `DJANGO_SECRET_KEY` from Render's environment values, then run:

   ```sh
   cd django_app
   python manage.py createsuperuser
   ```

7. Sign in and confirm **My listings** appears in the header. Staff accounts also see **Manage** and the pickup desk.

## Payments

The deployed app remains configured for the M-Pesa/Pesapal sandbox. This allows development without initiating live charges. To test Daraja callbacks, add sandbox credentials in the Render service environment. For real payments, Safaricom and Pesapal merchant accounts must be approved and live credentials must be configured as Render secrets. Change `PAYMENT_ENVIRONMENT` to `live` only after completing provider approval and callback testing.

Payment credentials must not be committed to Git or pasted into chat. `PAYMENT_PUBLIC_BASE_URL` is set to the deployed HTTPS origin in the Blueprint; register the Pesapal IPN only after the final public hostname is confirmed.

See [`django_app/README.md`](django_app/README.md) for local setup, account workflow, and payment environment variables.
