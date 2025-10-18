# Coolking Taj Temperature Monitoring System - Production Deployment Guide

## Prerequisites

- Python 3.8 or higher
- pip (Python package installer)
- Virtual environment (recommended)

## Installation

1. **Clone/Copy the application files to your server**

2. **Create a virtual environment (recommended)**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up environment variables (optional but recommended)**
   ```bash
   export FLASK_ENV=production
   export SECRET_KEY="your-super-secret-production-key"
   export DATABASE_URL="sqlite:///monitoring.db"  # Or PostgreSQL/MySQL URL
   ```

## Database Setup

1. **Initialize the database**
   ```bash
   flask init-db
   ```

2. **Clear test data (if migrating from development)**
   ```bash
   flask clear-data
   ```

## Production Deployment

### Using Gunicorn (Recommended)

1. **Start with Gunicorn configuration file**
   ```bash
   gunicorn --config gunicorn.conf.py wsgi:app
   ```

2. **Or use the provided startup script**
   ```bash
   python start_production.py
   ```

3. **Run as a service (systemd example)**
   Create `/etc/systemd/system/coolking-monitoring.service`:
   ```ini
   [Unit]
   Description=Coolking Taj Temperature Monitoring System
   After=network.target

   [Service]
   Type=notify
   User=www-data
   WorkingDirectory=/path/to/coolking-monitoring
   Environment="FLASK_ENV=production"
   ExecStart=/path/to/venv/bin/gunicorn --config gunicorn.conf.py wsgi:app
   ExecReload=/bin/kill -s HUP $MAINPID
   Restart=always

   [Install]
   WantedBy=multi-user.target
   ```

   Then:
   ```bash
   sudo systemctl enable coolking-monitoring
   sudo systemctl start coolking-monitoring
   ```

## Web Server Configuration (Nginx)

Create nginx configuration:
```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # Static files (if serving separately)
    location /static {
        alias /path/to/app/static;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
```

## Security Considerations

1. **Change the secret key**
   - Set `SECRET_KEY` environment variable to a long, random string

2. **Use HTTPS in production**
   - Configure SSL certificate
   - Update `SESSION_COOKIE_SECURE = True` in production config

3. **Database security**
   - Use PostgreSQL/MySQL for production instead of SQLite
   - Set up proper database user permissions

4. **Firewall configuration**
   - Only expose ports 80 (HTTP) and 443 (HTTPS)
   - Block direct access to port 5000

## Monitoring and Logs

- **Application logs**: `logs/gunicorn_error.log`
- **Access logs**: `logs/gunicorn_access.log`
- **System logs**: `journalctl -u coolking-monitoring -f`

## ESP32 Configuration

Ensure ESP32 devices send data to:
- **Endpoint**: `http://your-domain.com/api/submit`
- **Method**: POST
- **Headers**:
  - `Content-Type: application/json`
  - `X-MAC-Address: <esp32_mac_address>`

## Default Credentials

- **Username**: `Tajhorizon`
- **Password**: `Cool2814`

**⚠️ IMPORTANT**: Change these credentials immediately after deployment using the web interface.

## Flask CLI Commands

- `flask init-db` - Initialize database
- `flask update-db` - Update database schema
- `flask clear-data` - Clear all sensor data
- `flask update-user` - Update user credentials

## Backup and Maintenance

1. **Database backup**
   ```bash
   cp monitoring.db monitoring.db.backup.$(date +%Y%m%d_%H%M%S)
   ```

2. **Log rotation**
   Configure logrotate for `/path/to/app/logs/*.log`

3. **Updates**
   - Stop service
   - Update code
   - Run `flask update-db` if schema changed
   - Restart service

## Troubleshooting

1. **Check service status**
   ```bash
   systemctl status coolking-monitoring
   ```

2. **View logs**
   ```bash
   tail -f logs/gunicorn_error.log
   ```

3. **Test database connection**
   ```bash
   python -c "from app import app, db; app.app_context().pushparent(); print('DB OK' if db.engine.execute('SELECT 1').scalar() else 'DB Error')"
   ```

4. **Test API endpoint**
   ```bash
   curl -X POST http://localhost:5000/api/submit \
     -H "Content-Type: application/json" \
     -H "X-MAC-Address: ec:e3:34:79:c5:d0" \
     -d '{"sensors":[{"address":"28-FF-AA-BB-CC-DD","temperature":25.5,"error":null}]}'
   ```