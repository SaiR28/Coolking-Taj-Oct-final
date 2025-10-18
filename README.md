# Coolking Taj Temperature Monitoring System

A comprehensive temperature monitoring system designed for Taj Horizon's cold storage facilities. This system collects data from ESP32 devices with DS18B20 temperature sensors and provides real-time monitoring through a web dashboard.

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Python](https://img.shields.io/badge/python-3.8+-blue.svg)
![Flask](https://img.shields.io/badge/flask-3.0+-green.svg)

## Features

### 🌡️ Temperature Monitoring
- Real-time temperature data collection from ESP32 devices
- Support for multiple DS18B20 sensors per device
- Configurable warning thresholds per sensor
- 24-hour statistical analysis (min, max, average)

### 📊 Dashboard & Visualization
- Live dashboard with sensor status cards
- Interactive temperature charts (24-hour history)
- Responsive design for desktop and mobile
- Color-coded alerts (normal, warning, offline)

### 🔧 Advanced Features
- **Robust Address Mapping**: Handles any ESP32 sensor address format
- **Data Export**: CSV export with configurable frequency (realtime, 5min, 15min, hourly, daily)
- **Error Tracking**: Displays ESP32 error messages in device information
- **MAC Address Security**: Whitelisted device authentication

### 🏢 Production Ready
- Gunicorn WSGI server configuration
- Nginx reverse proxy setup
- Systemd service integration
- Comprehensive logging
- Automated Ubuntu deployment

## Quick Start

### Local Development

```bash
# Clone the repository
git clone https://github.com/yourusername/coolking-monitoring.git
cd coolking-monitoring

# Set up virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Initialize database
flask init-db

# Run development server
python app.py
```

Access the application at `http://localhost:5000`

### Production Deployment (Ubuntu EC2)

```bash
# Clone repository on your server
git clone https://github.com/yourusername/coolking-monitoring.git
cd coolking-monitoring

# Run automated deployment script
chmod +x deploy_ubuntu.sh
./deploy_ubuntu.sh
```

See [UBUNTU_DEPLOYMENT.md](UBUNTU_DEPLOYMENT.md) for detailed deployment instructions.

## Default Credentials

- **Username**: `Tajhorizon`
- **Password**: `Cool2814`

> ⚠️ **Security Notice**: Change these credentials immediately after deployment!

## API Documentation

### Submit Sensor Data

```http
POST /api/submit
Content-Type: application/json
X-MAC-Address: {esp32_mac_address}
```

**Request Body:**
```json
{
  "sensors": [
    {
      "address": "28-C9-98-72-40-24-0B-DA",
      "temperature": 25.5,
      "error": null
    }
  ]
}
```

**Supported Address Formats:**
- Standard: `28-C9-98-72-40-24-0B-DA`
- Colon-separated: `28:C9:98:72:40:24:0B:DA`
- Raw hex: `28C99872402400BDA`
- Mixed case: `28-c9-98-72-40-24-0b-da`

## Configuration

### Environment Variables

```bash
FLASK_ENV=production              # Application environment
SECRET_KEY=your-secret-key       # Session encryption key
DATABASE_URL=sqlite:///monitoring.db  # Database connection string
```

### Sensor Configuration

Edit `SENSOR_NAME_MAP` in `app.py` to configure friendly sensor names:

```python
SENSOR_NAME_MAP = {
    "28-C9-98-72-40-24-0B-DA": "Meat deep freezer",
    "28-86-8C-4C-9E-23-0B-36": "Fish Deep Freezer",
    # Add your sensors here
}
```

### MAC Address Whitelist

Update `ALLOWED_MAC_ADDRESSES` in `app.py`:

```python
ALLOWED_MAC_ADDRESSES = {
    'ec:e3:34:79:c5:d0',
    '38:18:2b:2f:37:70',
    # Add your ESP32 MAC addresses
}
```

## Management Commands

```bash
flask init-db      # Initialize database tables
flask update-db    # Update database schema
flask clear-data   # Clear all sensor data
flask update-user  # Update user credentials
```

## System Architecture

```
ESP32 Devices → API Endpoint → Flask Application → SQLite Database
                     ↓
              Web Dashboard ← Nginx Reverse Proxy ← Users
```

### Components

- **Flask Web Application**: Core application with dashboard and API
- **SQLAlchemy**: Database ORM for data management
- **Gunicorn**: Production WSGI server
- **Nginx**: Reverse proxy and static file serving
- **Chart.js**: Interactive temperature visualizations

## File Structure

```
├── app.py                 # Main Flask application
├── wsgi.py               # WSGI entry point for production
├── config.py             # Configuration management
├── requirements.txt      # Python dependencies
├── gunicorn.conf.py     # Gunicorn configuration
├── deploy_ubuntu.sh     # Automated deployment script
├── templates/           # HTML templates
│   ├── dashboard.html   # Main dashboard
│   ├── detail.html      # Sensor detail view
│   └── login.html       # Login page
├── static/              # Static assets (CSS, JS, images)
├── logs/                # Application logs (created automatically)
└── monitoring.db        # SQLite database (created automatically)
```

## Database Schema

- **User**: Authentication and user management
- **Device**: ESP32 device registration
- **Sensor**: Individual DS18B20 sensors
- **Reading**: Temperature measurements
- **SensorThreshold**: Per-sensor warning limits

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## Security Considerations

- Change default credentials immediately
- Use HTTPS in production
- Regularly update dependencies
- Monitor access logs
- Set up database backups
- Use strong secret keys

## Monitoring & Maintenance

### Log Files
- Application: `logs/gunicorn_error.log`
- Access: `logs/gunicorn_access.log`
- System: `sudo journalctl -u coolking-monitoring`

### Health Checks
```bash
# Test application
curl http://localhost/

# Test API
curl -X POST http://localhost/api/submit \
  -H "Content-Type: application/json" \
  -H "X-MAC-Address: ec:e3:34:79:c5:d0" \
  -d '{"sensors":[{"address":"28-FF-AA-BB-CC-DD","temperature":25.5}]}'
```

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For support, please contact the development team or create an issue in the GitHub repository.

---

**Built for Taj Horizon** - Professional temperature monitoring for cold storage facilities.