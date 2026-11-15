# Azure VM deployment (Ubuntu 24.04)

This deploys the private GitHub copy to `/opt/ai-job-search`. It does not push to the upstream repository.

## Before first deploy

1. In Azure DNS (or your DNS provider), set the `aijobsearch.me` A record to `20.219.49.3`.
2. In the VM Network Security Group, allow inbound TCP 80 and 443. Restrict SSH (22) to your own IP.
3. Connect to the VM using your own SSH client. Install Docker Engine and the Docker Compose plugin from Docker's official Ubuntu instructions.
4. Create a read-only GitHub deploy key on the VM and add its public key to the **private deployment repository**. Clone that private repository into `/opt/ai-job-search`. Keep the existing local `origin` untouched; the VM's `origin` must be the private deployment repository.
5. Create the production environment file on the VM using `deploy/production.env.example` as a reference. Keep it at `/opt/ai-job-search/.env`, set restrictive permissions (`chmod 600 .env`), and enter secrets directly on the VM. Do not copy `.env` into GitHub. Generate `POSTGRES_PASSWORD` as hexadecimal (for example `openssl rand -hex 32`) so it is safe inside the database URL. Generate a separate `SECRET_KEY` with `openssl rand -hex 32`.
   - Password reset requires a working SMTP server. Set `SMTP_HOST`, `SMTP_PORT` (STARTTLS commonly uses 587), `SMTP_FROM_EMAIL`, and `SMTP_USE_TLS`. If authentication is required, set both `SMTP_USERNAME` and `SMTP_PASSWORD`; leave both empty when the server accepts unauthenticated delivery. Password reset requests return a safe configuration-unavailable response until the minimum SMTP settings are present. Keep SMTP credentials only in the VM's `.env`.
   - Delivery runs in the background to keep registered and unregistered email responses identical. If a configured SMTP server rejects or cannot deliver a message, the API logs only a generic delivery failure (no recipient or reset link); the neutral page message means the request was accepted, not proof the message reached the inbox.
   - Other email notifications remain optional. SMTP must support STARTTLS when `SMTP_USE_TLS=true`; implicit-TLS-only port 465 is not supported by this SMTP sender.
6. Create the named external data volumes once, without deleting or pruning any existing volumes:

   ```sh
   docker volume create ai-job-search_postgres_data
   docker volume create ai-job-search_redis_data
   docker volume create ai-job-search_uploads_data
   ```

7. Validate and start the app from the project directory:

   ```sh
   docker compose -p ai-job-search -f docker-compose.prod.yml --env-file .env config --quiet
   docker compose -p ai-job-search -f docker-compose.prod.yml --env-file .env up -d --build
   docker compose -p ai-job-search -f docker-compose.prod.yml ps
   ```

Caddy listens on ports 80/443 and obtains/renews the Let's Encrypt certificate for `aijobsearch.me`; DNS and both inbound ports must be ready first. Persistent database, Redis, and uploads use external volumes. Never use `docker compose down -v` or `docker volume prune` for this deployment.

The application startup migration advances Alembic to revision `009`, which adds `users.token_version` with a default of zero. This additive column lets successful password resets revoke existing access and refresh JWTs. It does not delete or rewrite user rows. Do not manually reset the database.

## Optional GitHub Actions deployment

After creating the private GitHub repository and adding the code, add repository secrets `AZURE_HOST` (`20.219.49.3`), `AZURE_SSH_USER`, `AZURE_SSH_PRIVATE_KEY` (the deployment SSH key), and `AZURE_KNOWN_HOSTS` (the VM host key obtained and verified out of band). The VM must have a separate read-only GitHub deploy key installed for cloning/pulling the private repo. Run the workflow manually once, or let it deploy on pushes to `master`.

The workflow only pulls the private repo and runs Compose config plus `up -d --build`; it does not reset migrations, delete volumes, or change Auto-Apply settings. Auto-Apply stays controlled by the app's existing user setting and is not enabled here.
