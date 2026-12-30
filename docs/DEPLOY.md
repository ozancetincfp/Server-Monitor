# Deploying the NOC and the probes

How the NOC and the probes run on the servers, how to deploy a new version, how to roll back,
and how to set up a new server.

Rules for every server step:

- Secrets (`API_KEY`, `SLACK_WEBHOOK_URL`, `MS_CLIENT_SECRET`, `SESSION_SECRET`) never go into git,
  chat, Slack or screenshots. They are handed over through a password manager or in person.
- firehouse-dev2 is shared with other sites: only touch the NOC's own files and services, and tell
  Yasin before a deploy. Ask him first before anything system-wide (packages, Apache modules, sudoers).
- If `sudo` asks for a password you don't know, press Ctrl+C. Don't guess.

## What runs where

### The NOC (cnoc.fireprotected.com, on firehouse-dev2)

| What | Where |
|---|---|
| Code: a git clone of `main`, owned by root | `/opt/cnoc` |
| Python environment (Python 3.12) | `/opt/cnoc/noc/.venv` |
| Settings and secrets (owner `root:cnoc`, mode 640) | `/opt/cnoc/noc/.env` |
| Database (SQLite, owner `cnoc`) | `/var/lib/cnoc/cnoc.db` |
| Slack report log | `/var/lib/cnoc/slack_report.log` |
| Service: runs as user `cnoc` on 127.0.0.1:8000 | `cnoc` (copy of `deploy/cnoc.service`) |
| Apache: HTTPS in front of 127.0.0.1:8000 | `/etc/apache2/sites-available/cnoc.conf` (copy of `deploy/cnoc.apache.conf`) and `cnoc-le-ssl.conf` (made by certbot) |
| Slack report: cron of user `cnoc`, every hour at :10 | `sudo crontab -u cnoc -l` |

The cron starts the report every hour, but it only sends during `SLACK_REPORT_HOURS`
(by default 8:10, 12:10 and 16:10 Los Angeles time). The cron line:

```
10 * * * * cd /opt/cnoc/noc && /opt/cnoc/noc/.venv/bin/python -m scripts.send_slack_report >> /var/lib/cnoc/slack_report.log 2>&1
```

### The probe (on every monitored server: firehouse-dev2, fc409-staging)

| What | Where |
|---|---|
| Probe program: one file, built by GitHub Actions | `/usr/local/bin/cfpitprobe` |
| Settings (owner root, mode 600) | `/etc/cfpitprobe/cfpitprobe.env` (from `deploy/cfpitprobe.env.example`) |
| Service | `cfpitprobe` (copy of `deploy/cfpitprobe.service`) |

The probe sends one report when it starts, then every `INTERVAL_SEC` seconds (3600 = 1 hour).

## NOC settings (`/opt/cnoc/noc/.env`)

`noc/.env.example` lists them all. Never put real values in git.

| Setting | Meaning |
|---|---|
| `API_KEY` | secret shared with the probes (the same value as in each `cfpitprobe.env`) |
| `DATABASE_URL` | on the server: `sqlite:////var/lib/cnoc/cnoc.db` (4 slashes = absolute path) |
| `WARNING_PERCENT`, `CRITICAL_PERCENT` | disk limits, default 80 and 90 |
| `OFFLINE_HOURS` | hours without a report before a server shows OFFLINE, default 2 |
| `SLACK_WEBHOOK_URL` | Slack webhook of the report channel (secret) |
| `SLACK_REPORT_HOURS`, `SLACK_REPORT_TIMEZONE` | when the report is sent, default `[8,12,16]` and `America/Los_Angeles` |
| `MS_TENANT_ID`, `MS_CLIENT_ID` | the Entra app "CFP NoC Portal" |
| `MS_CLIENT_SECRET` | the Entra app's client secret (secret) |
| `MS_REDIRECT_URI` | on the server: `https://cnoc.fireprotected.com/auth/callback` |
| `SESSION_SECRET` | signs the login cookie: long random text (secret) |
| `SESSION_HOURS` | how long a sign-in lasts, default 8 |
| `SESSION_HTTPS_ONLY` | `true` on the server |

A new `SESSION_SECRET` can be made with:

```
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

If the NOC refuses to start, `sudo journalctl -u cnoc -n 30 --no-pager` names the setting that is wrong.

## Deploying a new version of the NOC

### Before

1. The change is merged into `main` with a pull request, and the **NOC tests** run on GitHub is green.
2. `docs/CHECKLIST.md` was checked on a Mac.
3. Yasin knows when. Pick a time between :15 and :55, so the Slack cron (at :10) doesn't run in the middle.

### On the server

```
ssh cnoc
```

1. Note the running version. This is the rollback point:

   ```
   sudo git -C /opt/cnoc log --oneline -1
   ```

2. Back up the database. `$(date +%Y%m%d-%H%M)` puts the date and time in the name,
   for example `cnoc.db.20270115-1420`:

   ```
   sudo cp -a /var/lib/cnoc/cnoc.db /var/lib/cnoc/cnoc.db.$(date +%Y%m%d-%H%M)
   ```

3. Get the new code. `--ff-only` refuses if the server's copy has changes of its own:

   ```
   sudo git -C /opt/cnoc pull --ff-only
   sudo git -C /opt/cnoc log --oneline -1
   ```

4. Install new packages (does nothing if `requirements.txt` didn't change):

   ```
   sudo /opt/cnoc/noc/.venv/bin/pip install -r /opt/cnoc/noc/requirements.txt
   ```

5. Update the database (does nothing if the new version has no new migration). Run it as `cnoc`,
   so the database stays owned by the NOC's user:

   ```
   cd /opt/cnoc/noc
   sudo -u cnoc .venv/bin/alembic upgrade head
   sudo -u cnoc .venv/bin/alembic current
   ```

   The last command must end with `(head)`.

6. Restart the NOC and check it:

   ```
   sudo systemctl restart cnoc
   systemctl is-active cnoc
   curl -s http://127.0.0.1:8000/health
   sudo journalctl -u cnoc -n 15 --no-pager
   ```

   Expected: `active`, `{"status":"ok"}`, and the log ends with `Application startup complete` and no `Traceback`.

7. In the browser: sign in at https://cnoc.fireprotected.com, check the dashboard and one server page.

### Rollback

If the new version doesn't work and the fix isn't obvious, go back to the rollback point from step 1:

```
sudo git -C /opt/cnoc reset --hard <rollback commit>
sudo systemctl restart cnoc
```

If the deploy ran a new migration (step 5 printed `Running upgrade ...`), the database has to go back
too. Then do this instead:

```
sudo systemctl stop cnoc
sudo git -C /opt/cnoc reset --hard <rollback commit>
sudo cp -a /var/lib/cnoc/cnoc.db.<date of the backup> /var/lib/cnoc/cnoc.db
sudo systemctl start cnoc
```

Reports that arrived between the backup and the rollback are lost; the probes send new ones every hour.

## Setting up the NOC on a new server

This is how firehouse-dev2 is set up. On a shared server, ask the owner first: steps 6 and 7 change Apache.

1. A system user for the NOC, and its data folder:

   ```
   sudo useradd --system --no-create-home --shell /usr/sbin/nologin cnoc
   sudo mkdir -p /var/lib/cnoc
   sudo chown cnoc:cnoc /var/lib/cnoc
   sudo chmod 750 /var/lib/cnoc
   ```

2. The code and its Python environment (Python 3.12, check with `python3.12 --version`):

   ```
   sudo git clone https://github.com/ozancetincfp/Server-Monitor.git /opt/cnoc
   sudo python3.12 -m venv /opt/cnoc/noc/.venv
   sudo /opt/cnoc/noc/.venv/bin/pip install -r /opt/cnoc/noc/requirements.txt
   ```

3. The settings. Protect the file first, then fill in the values (see the settings table):

   ```
   sudo cp /opt/cnoc/noc/.env.example /opt/cnoc/noc/.env
   sudo chown root:cnoc /opt/cnoc/noc/.env
   sudo chmod 640 /opt/cnoc/noc/.env
   sudo nano /opt/cnoc/noc/.env
   ```

4. The database:

   ```
   cd /opt/cnoc/noc
   sudo -u cnoc .venv/bin/alembic upgrade head
   ```

5. The service:

   ```
   sudo cp /opt/cnoc/deploy/cnoc.service /etc/systemd/system/cnoc.service
   sudo systemctl daemon-reload
   sudo systemctl enable --now cnoc
   curl -s http://127.0.0.1:8000/health
   ```

6. Apache in front of the NOC (the DNS name must already point to the server):

   ```
   sudo a2enmod proxy proxy_http
   sudo cp /opt/cnoc/deploy/cnoc.apache.conf /etc/apache2/sites-available/cnoc.conf
   sudo a2ensite cnoc
   sudo apache2ctl configtest
   sudo systemctl reload apache2
   ```

   Only reload when `configtest` says `Syntax OK`: a broken config would take down every site on the server.

7. HTTPS with Let's Encrypt. certbot writes `cnoc-le-ssl.conf` and adds the http to https redirect:

   ```
   sudo certbot --apache -d cnoc.fireprotected.com
   ```

8. The Slack report: add the cron line from "What runs where":

   ```
   sudo EDITOR=nano crontab -u cnoc -e
   ```

9. Microsoft sign-in: in the Entra app "CFP NoC Portal", add `https://<name>/auth/callback` as a redirect URI,
   and assign the people who may sign in (the app requires assignment).

## The probe

### Getting the program

GitHub builds it when something in `probe/` or `deploy/` changes on `main`, or by hand with
**Run workflow**: GitHub → Actions → **Build cfpitprobe** → the latest green run → Artifacts →
**cfpitprobe-linux-x86_64**. Unzip it on the Mac. Inside are `probe/dist/cfpitprobe`,
`deploy/cfpitprobe.service` and `deploy/cfpitprobe.env.example`. Run the `scp` commands below
from the unzipped folder.

The servers have no SFTP, so `scp` needs `-O` (the older copy protocol).

### Installing on a new server

`<server>` is the SSH name, for example `fc409`:

```
scp -O probe/dist/cfpitprobe deploy/cfpitprobe.service deploy/cfpitprobe.env.example <server>:/tmp/
ssh <server>
sudo install -m 755 /tmp/cfpitprobe /usr/local/bin/cfpitprobe
sudo install -m 644 /tmp/cfpitprobe.service /etc/systemd/system/cfpitprobe.service
sudo mkdir -p /etc/cfpitprobe
sudo install -m 600 /tmp/cfpitprobe.env.example /etc/cfpitprobe/cfpitprobe.env
sudo nano /etc/cfpitprobe/cfpitprobe.env
```

In the settings, set `NOC_URL=https://cnoc.fireprotected.com` and the `API_KEY`. Then:

```
sudo systemctl daemon-reload
sudo systemctl enable --now cfpitprobe
sudo journalctl -u cfpitprobe -n 3 --no-pager
rm /tmp/cfpitprobe /tmp/cfpitprobe.service /tmp/cfpitprobe.env.example
```

The log must say `Report sent for <host>: N disks`. `install -m` copies a file and sets its permissions in one step.

### Updating the program

```
scp -O probe/dist/cfpitprobe <server>:/tmp/
ssh <server>
sudo install -m 755 /tmp/cfpitprobe /usr/local/bin/cfpitprobe
sudo systemctl restart cfpitprobe
sudo journalctl -u cfpitprobe -n 3 --no-pager
rm /tmp/cfpitprobe
```

## Logs and quick checks

| What | Command |
|---|---|
| NOC log | `sudo journalctl -u cnoc -n 50 --no-pager` |
| NOC health | `curl -s http://127.0.0.1:8000/health` |
| Apache errors for the NOC | `sudo tail -20 /var/log/apache2/cnoc_error.log` |
| Slack report log | `sudo tail -20 /var/lib/cnoc/slack_report.log` |
| Send the Slack report now | `cd /opt/cnoc/noc && sudo -u cnoc .venv/bin/python -m scripts.send_slack_report --now` |
| Probe log | `sudo journalctl -u cfpitprobe -n 20 --no-pager` |
| Database version | `cd /opt/cnoc/noc && sudo -u cnoc .venv/bin/alembic current` |
