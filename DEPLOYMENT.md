# Django deployment guide

## Deployment status

PantryPulse has not been deployed to Render yet. The root [`render.yaml`](render.yaml) is the deployment Blueprint for the Django app and its PostgreSQL database. The app will become public after the Blueprint is connected to the GitHub repository, its plan is approved, and the first build succeeds.

## Resources and cost

The Blueprint uses the smallest always-on web plan and persistent PostgreSQL plan currently available: `0.5c-512mb` for the web service and `0.1c-256mb` for the database, both in Frankfurt. The database starts with 1 GB of storage. At current Render rates that is about **$13.30/month** total: $7 for the web service, $6 for database compute, and $0.30 for database storage. More storage or usage can increase the bill. Render shows the plan and billing details in the Blueprint review before provisioning; check that screen before approving. The free web service sleeps when idle, and free Postgres expires after 30 days, so neither is configured for this deployment.

## Create the Blueprint

1. Push the repository to GitHub and create a Render account or sign in.
2. In Render, choose **New + → Blueprint**, connect `MACCUE/community-Pantrypulse`, and select `main`.
3. Review the planned web service and database. Confirm the region and recurring costs before approving the Blueprint.
4. Approve the plan to provision the resources and start the first deploy. The Blueprint generates `DJANGO_SECRET_KEY` and `PAYMENT_WEBHOOK_SECRET`, links `DATABASE_URL` to the PostgreSQL service, collects static files, applies migrations, and starts Gunicorn on Render's assigned port.
5. Wait for the service health check at `/` to pass. The initial site URL is `https://community-pantrypulse-django.onrender.com`.
6. In the service shell, create a staff account:

   ```sh
   cd django_app
   python manage.py createsuperuser
   ```

7. Sign in and confirm **My listings** appears in the header. Staff accounts also see **Manage** and the pickup desk.

## Payments

The deployed app remains configured for the M-Pesa/Pesapal sandbox. This allows development without initiating live charges. To test Daraja callbacks, add sandbox credentials in the Render service environment. For real payments, Safaricom and Pesapal merchant accounts must be approved and live credentials must be configured as Render secrets. Change `PAYMENT_ENVIRONMENT` to `live` only after completing provider approval and callback testing.

Payment credentials must not be committed to Git or pasted into chat. `PAYMENT_PUBLIC_BASE_URL` is set to the deployed HTTPS origin in the Blueprint; register the Pesapal IPN only after the final public hostname is confirmed.

See [`django_app/README.md`](django_app/README.md) for local setup, account workflow, and payment environment variables.
