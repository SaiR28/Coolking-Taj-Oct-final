# Quick Ubuntu EC2 Deployment Guide

## Method 1: Automated Deployment (Recommended)

After pushing to GitHub and cloning on your Ubuntu EC2:

```bash
# Clone your repository
git clone https://github.com/yourusername/coolking-monitoring.git
cd coolking-monitoring

# Make deployment script executable
chmod +x deploy_ubuntu.sh

# Run deployment script
./deploy_ubuntu.sh
```

The script will automatically:
- Install all dependencies
- Set up virtual environment
- Initialize database
- Configure Nginx
- Set up systemd service
- Configure firewall
- Start all services

## Method 2: Manual Step-by-Step

### 1. System Setup
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3 python3-pip python3-venv nginx git
```

### 2. Application Setup
```bash
# Create app directory
sudo mkdir -p /opt/coolking-monitoring
sudo chown $USER:$USER /opt/coolking-monitoring
cd /opt/coolking-monitoring

# Clone your repo (replace with your GitHub URL)
git clone https://github.com/yourusername/coolking-monitoring.git .

# Set up Python environment
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. Database Setup
```bash
export FLASK_ENV=production
flask init-db
```

### 4. Environment Configuration
```bash
cp .env.example .env
# Edit .env file with your production values
nano .env
```

### 5. Create Systemd Service
```bash
sudo nano /etc/systemd/system/coolking-monitoring.service
```

Copy this content:
```ini
[Unit]
Description=Coolking Taj Temperature Monitoring System
After=network.target

[Service]
Type=notify
User=ubuntu
WorkingDirectory=/opt/coolking-monitoring
Environment="PATH=/opt/coolking-monitoring/venv/bin"
Environment="FLASK_ENV=production"
ExecStart=/opt/coolking-monitoring/venv/bin/gunicorn --config gunicorn.conf.py wsgi:app
ExecReload=/bin/kill -s HUP $MAINPID
Restart=always

[Install]
WantedBy=multi-user.target
```

### 6. Configure Nginx
```bash
sudo nano /etc/nginx/sites-available/coolking-monitoring
```

Copy this content:
```nginx
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

### 7. Enable and Start Services
```bash
# Enable site
sudo ln -sf /etc/nginx/sites-available/coolking-monitoring /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default

# Start services
sudo systemctl daemon-reload
sudo systemctl enable coolking-monitoring
sudo systemctl start coolking-monitoring
sudo systemctl restart nginx
```

### 8. Configure Firewall
```bash
sudo ufw allow 22
sudo ufw allow 80
sudo ufw allow 443
sudo ufw enable
```

## Accessing Your Application

1. **Get your EC2 public IP:**
   ```bash
   curl http://169.254.169.254/latest/meta-data/public-ipv4
   ```

2. **Open in browser:**
   ```
   http://YOUR_EC2_PUBLIC_IP
   ```

3. **Login credentials:**
   - Username: `Tajhorizon`
   - Password: `Cool2814`

## Monitoring and Troubleshooting

### Check Service Status
```bash
sudo systemctl status coolking-monitoring
sudo systemctl status nginx
```

### View Logs
```bash
# Application logs
tail -f /opt/coolking-monitoring/logs/gunicorn_error.log

# System logs
sudo journalctl -u coolking-monitoring -f

# Nginx logs
sudo tail -f /var/log/nginx/error.log
```

### Restart Services
```bash
sudo systemctl restart coolking-monitoring
sudo systemctl restart nginx
```

### Test API Endpoint
```bash
curl -X POST http://localhost/api/submit \
  -H "Content-Type: application/json" \
  -H "X-MAC-Address: ec:e3:34:79:c5:d0" \
  -d '{"sensors":[{"address":"28-FF-AA-BB-CC-DD","temperature":25.5,"error":null}]}'
```

## Security Hardening (Recommended)

1. **Change default password immediately**
2. **Set up SSL/HTTPS:**
   ```bash
   sudo apt install certbot python3-certbot-nginx
   sudo certbot --nginx -d your-domain.com
   ```

3. **Set up database backups:**
   ```bash
   # Add to crontab
   0 2 * * * cp /opt/coolking-monitoring/monitoring.db /backup/monitoring_$(date +\%Y\%m\%d).db
   ```

4. **Monitor disk space and logs**

## Updating the Application

```bash
cd /opt/coolking-monitoring
git pull origin main
source venv/bin/activate
pip install -r requirements.txt
flask update-db  # If database schema changed
sudo systemctl restart coolking-monitoring
```