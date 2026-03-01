# AhaShine Online Deployment + Data Safety

## 1) Data files

- Main DB: `AHA_DB_PATH` (default: `./aha.db`)
- Backup folder: `AHA_BACKUP_DIR` (default: `./backups`)
- Keep newest backups: `AHA_MAX_BACKUPS` (default: `120`)

The server now:

- makes a startup backup before schema init
- makes a new backup after every important data mutation:
  - register account
  - booking create/cancel
  - staff accept/reject/complete/no-show
  - invoice create/update
  - service/staff admin changes
  - notifications

## 2) Suggested production env

```bash
export AHA_DB_PATH=/var/lib/ahashine/aha.db
export AHA_BACKUP_DIR=/var/lib/ahashine/backups
export AHA_MAX_BACKUPS=500
export PORT=8000
python3 server.py
```

## 3) Reverse proxy

Put Nginx/Cloudflare in front of app and route domain to app port.

## 4) Upgrade safety

Current schema updates are additive (`ALTER TABLE ... ADD COLUMN`) and do not drop existing data.
Always keep DB path stable between deployments.
