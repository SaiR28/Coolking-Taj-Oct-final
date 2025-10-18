#!/bin/bash

# Ubuntu EC2 Deployment Script for Coolking Taj Temperature Monitoring System
# Run this script as: bash deploy_ubuntu.sh

set -e  # Exit on any error

echo "🚀 Starting deployment of Coolking Taj Monitoring System on Ubuntu EC2..."

# Update system packages
echo "📦 Updating system packages..."
sudo apt update && sudo apt upgrade -y

# Install required system packages
echo "📦 Installing system dependencies..."
sudo apt install -y python3 python3-pip python3-venv nginx git curl

# Create application directory
APP_DIR="/opt/coolking-monitoring"
echo "📁 Creating application directory: $APP_DIR"
sudo mkdir -p $APP_DIR
sudo chown $USER:$USER $APP_DIR
cd $APP_DIR

# Clone or copy application (replace with your GitHub repo URL)
echo "📥 Downloading application..."
# Uncomment the line below and replace with your GitHub repo URL
# git clone https://github.com/yourusername/coolking-monitoring.git .

# Create Python virtual environment
echo "🐍 Creating Python virtual environment..."
python3 -m venv venv
source venv/bin/activate

# Install Python dependencies
echo "📦 Installing Python dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

# Set up environment variables
echo "⚙️ Setting up environment variables..."
cp .env.example .env
# Edit .env file with production values
sed -i 's/FLASK_ENV=production/FLASK_ENV=production/' .env
sed -i 's/your-super-secret-production-key-change-this/'"$(openssl rand -base64 32)"'/' .env

# Initialize database
echo "🗄️ Initializing database..."
export FLASK_ENV=production
flask init-db

# Create logs directory with proper permissions
echo "📝 Setting up logging..."
mkdir -p logs
chmod 755 logs

# Create systemd service file
echo "🔧 Creating systemd service..."
sudo tee /etc/systemd/system/coolking-monitoring.service > /dev/null <<EOF
[Unit]
Description=Coolking Taj Temperature Monitoring System
After=network.target

[Service]
Type=notify
User=$USER
WorkingDirectory=$APP_DIR
Environment="PATH=$APP_DIR/venv/bin"
Environment="FLASK_ENV=production"
ExecStart=$APP_DIR/venv/bin/gunicorn --config gunicorn.conf.py wsgi:app
ExecReload=/bin/kill -s HUP \$MAINPID
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

# Configure Nginx
echo "🌐 Configuring Nginx..."
sudo tee /etc/nginx/sites-available/coolking-monitoring > /dev/null <<EOF
server {
    listen 80;
    server_name _;  # Replace with your domain

    client_max_body_size 1M;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_connect_timeout 30s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }

    # Health check endpoint
    location /health {
        proxy_pass http://127.0.0.1:5000/;
        access_log off;
    }
}
EOF

# Enable Nginx site
sudo ln -sf /etc/nginx/sites-available/coolking-monitoring /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default

# Test Nginx configuration
sudo nginx -t

# Configure firewall
echo "🔒 Configuring firewall..."
sudo ufw allow 22/tcp    # SSH
sudo ufw allow 80/tcp    # HTTP
sudo ufw allow 443/tcp   # HTTPS
sudo ufw --force enable

# Start services
echo "🚀 Starting services..."
sudo systemctl daemon-reload
sudo systemctl enable coolking-monitoring
sudo systemctl start coolking-monitoring
sudo systemctl enable nginx
sudo systemctl restart nginx

# Wait a moment for services to start
sleep 5

# Check service status
echo "✅ Checking service status..."
if sudo systemctl is-active --quiet coolking-monitoring; then
    echo "✅ Coolking Monitoring service is running"
else
    echo "❌ Coolking Monitoring service failed to start"
    sudo journalctl -u coolking-monitoring --no-pager -l
fi

if sudo systemctl is-active --quiet nginx; then
    echo "✅ Nginx is running"
else
    echo "❌ Nginx failed to start"
    sudo nginx -t
fi

# Get EC2 public IP
PUBLIC_IP=$(curl -s http://169.254.169.254/latest/meta-data/public-ipv4 2>/dev/null || echo "localhost")

echo ""
echo "🎉 Deployment completed!"
echo ""
echo "📋 Application Details:"
echo "   • URL: http://$PUBLIC_IP"
echo "   • Username: Tajhorizon"
echo "   • Password: Cool2814"
echo ""
echo "📝 Log Files:"
echo "   • Application: $APP_DIR/logs/gunicorn_error.log"
echo "   • Access: $APP_DIR/logs/gunicorn_access.log"
echo "   • System: sudo journalctl -u coolking-monitoring -f"
echo ""
echo "🔧 Useful Commands:"
echo "   • Restart service: sudo systemctl restart coolking-monitoring"
echo "   • Check status: sudo systemctl status coolking-monitoring"
echo "   • View logs: sudo journalctl -u coolking-monitoring -f"
echo "   • Check database: cd $APP_DIR && source venv/bin/activate && flask clear-data"
echo ""
echo "⚠️  Important Security Notes:"
echo "   • Change default password immediately at http://$PUBLIC_IP"
echo "   • Set up HTTPS/SSL certificate for production"
echo "   • Review firewall settings"
echo "   • Set up regular database backups"
echo ""
echo "🔍 Testing API endpoint:"
echo "curl -X POST http://$PUBLIC_IP/api/submit \\"
echo "  -H 'Content-Type: application/json' \\"
echo "  -H 'X-MAC-Address: ec:e3:34:79:c5:d0' \\"
echo "  -d '{\"sensors\":[{\"address\":\"28-FF-AA-BB-CC-DD\",\"temperature\":25.5,\"error\":null}]}'"