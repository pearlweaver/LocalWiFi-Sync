# Phase 2 backend integration and VM2 deployment

## Test the frontend integration on the laptop

Start local PostgreSQL 16 and configure the repository root `.env` using `.env.example`. Set `DATABASE_URL` to the local database and `COOKIE_SECURE=false`. With the backend dependencies installed, run from the repository root:

```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

The Vue app should call relative paths under `/api/v1/`, with Vite proxying `/api` to `http://127.0.0.1:8000`. Verify login and `GET /api/v1/auth/me`, which returns `memberships` with `network_id` and `role` per network. Submit a record through `POST /api/v1/records` with `title`, `phone`, and `description`. Refresh the app and confirm `GET /api/v1/records` still returns the saved record. See [the API contract](API.md) for request and response details.

## Prepare VM2

Use Ubuntu Server 24.04 with Python 3.12 and PostgreSQL 16. Replace `XX` with the last two digits of the lower roll number, using the same subnet as VM1. Set VM2 to `192.168.XX.20/24` on its host-only adapter with no gateway on that adapter. The NAT adapter supplies the default route for package installation. VM1 uses `192.168.XX.10`. Check `hostname`, `ip addr`, `ip route`, and reachability from VM1 before proceeding.

## Install the backend

On VM2, install the required packages and create a service account once:

```bash
sudo apt update
sudo apt install -y python3.12-venv postgresql-16 curl openssh-server
sudo useradd --system --user-group --home-dir /opt/localwifi-sync --shell /usr/sbin/nologin localwifi
sudo install -d -m 0755 -o localwifi -g localwifi /opt/localwifi-sync
```

From the laptop, run the following from the repository root after committing the revision you want to deploy. Replace `your-vm-user` and `XX`. This transfers the local commit over SSH without publishing it to GitHub.

```powershell
$archive = Join-Path $env:TEMP 'localwifi-vm2.tar'
git archive --format=tar --output=$archive HEAD backend .env.example
scp $archive your-vm-user@192.168.XX.20:~/
```

On VM2, extract it and install the dependencies:

```bash
sudo tar -xf ~/localwifi-vm2.tar -C /opt/localwifi-sync
sudo chown -R localwifi:localwifi /opt/localwifi-sync
cd /opt/localwifi-sync
sudo -u localwifi python3.12 -m venv .venv
sudo -u localwifi .venv/bin/python -m pip install -r backend/requirements.txt
```

## Configure PostgreSQL and the application

Set `listen_addresses = 'localhost'` and `password_encryption = 'scram-sha-256'` in `/etc/postgresql/16/main/postgresql.conf`. Add these rules to `/etc/postgresql/16/main/pg_hba.conf` above any general `local` or `host` rules. PostgreSQL uses the first matching rule.

```text
local   all            localwifi                      reject
host    localwifi_sync localwifi   127.0.0.1/32       scram-sha-256
host    all            localwifi   0.0.0.0/0          reject
host    all            localwifi   ::/0               reject
```

```bash
sudo systemctl enable --now postgresql
sudo systemctl restart postgresql@16-main
sudo -u postgres psql
```

At the `psql` prompt, create the application account and database once. Set a strong URL-safe password when prompted. If the database and role already exist, use the existing database and confirm that the app role owns it.

```sql
CREATE ROLE localwifi LOGIN;
\password localwifi
CREATE DATABASE localwifi_sync OWNER localwifi;
\q
```

On a fresh deployment, create the environment file:

```bash
sudo install -m 0600 -o localwifi -g localwifi .env.example .env
sudoedit /opt/localwifi-sync/.env
```

Set `DATABASE_URL` to the app’s database using `127.0.0.1:5432`, `SERVER_IP` to `192.168.XX.20`, and `COOKIE_SECURE=false` for Phase 2 HTTP. Follow the instructions in the example to generate the JWT secret and Fernet key. Retain the existing Fernet key when deploying against a database with encrypted data.

## Start and verify the service

```bash
sudo install -m 0644 backend/deploy/localwifi-api.service /etc/systemd/system/localwifi-api.service
sudo systemd-analyze verify /etc/systemd/system/localwifi-api.service
sudo systemctl daemon-reload
sudo systemctl enable --now localwifi-api
sudo systemctl status localwifi-api postgresql@16-main --no-pager
sudo ss -tulnp
curl --fail http://192.168.XX.20:8000/api/v1/health
```

The API should listen at `192.168.XX.20:8000`, PostgreSQL should listen only on loopback, and the health response should contain VM2’s hostname and `"database": true`. The service prepares the schema before Gunicorn starts. An existing Phase 1 database gains the optional description column on startup. For startup errors, run `sudo journalctl -u localwifi-api -b --no-pager`.

Reboot VM2 and repeat the status, listeners, and health checks. From VM1, check the API at `http://api.lab.local:8000/api/v1/health` once your partner has mapped that name to VM2. From the laptop, use VM1’s Nginx address for login, record creation, and listing. Verify the same saved record reappears after refresh. Capture the health response through VM1 and keep each VM’s hostname visible in terminal evidence.
