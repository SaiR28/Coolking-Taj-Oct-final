import os
import json
import re
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, session, Response
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import datetime, timedelta
import pytz
import csv
import io

# --- Application Configuration ---
from config import config

def create_app(config_name=None):
    """Application factory pattern"""
    app = Flask(__name__)

    # Load configuration
    config_name = config_name or os.environ.get('FLASK_ENV', 'default')
    app.config.from_object(config[config_name])
    config[config_name].init_app(app)

    return app

# Create app instance
config_name = os.environ.get('FLASK_ENV', 'production' if not os.environ.get('FLASK_DEBUG') else 'development')
app = create_app(config_name)

db = SQLAlchemy(app)
# Define the timezone for India Standard Time
IST = pytz.timezone('Asia/Kolkata')

# --- MAC Address Whitelist for ESP32 Devices ---
# Only devices with these MAC addresses are allowed to submit data.
ALLOWED_MAC_ADDRESSES = {
    'ec:e3:34:79:c5:d0',
    '38:18:2b:2f:37:70',
    'ec:e3:34:79:02:68',
    'ec:e3:34:b2:ba:e4',
    '38:18:2b:30:34:24',
    'ec:e3:34:79:cd:24',
    '00:00:00:00:00:00'  # Temporary for ESP32 with MAC reading issue
}

# --- Predefined Sensor Names (from sensor_address.txt) ---
# This map is used to assign a friendly name when a sensor is first discovered.
# Addresses are normalized (uppercase, spaces replaced with hyphens).
SENSOR_NAME_MAP = {
    # Use normalized format with leading zeros for consistency
    "28-C9-98-72-40-24-0B-DA": "Meat deep freezer",
    "28-86-8C-4C-9E-23-0B-36": "Fish Deep Freezer",
    "28-C4-51-F7-40-24-0B-19": "Main Store Walk-in",
    "28-64-EE-E4-40-24-0B-D5": "Meat Fish Walk-in",
    "28-C2-E3-D4-40-24-0B-9F": "Banquet Walk-in",
    "28-19-5F-2C-40-24-0B-A0": "Cafeteria Walk-in",
    "28-10-0A-8B-9E-23-0B-DD": "Garde Walk-in",
    "28-31-AA-EC-40-24-0B-FA": "Veg Walk-in",
    "28-37-3F-46-40-24-0B-9F": "Service Bar walk-in",
    "28-F2-4E-FF-B1-23-06-FC": "Garbage Area walk-in",
    "28-B5-CD-47-40-24-0B-B1": "BLD Fruit Walk-in",
    "28-9F-BD-BB-40-24-0B-C6": "Liqour Walk-in",
    "28-95-8F-C0-9E-23-0B-B1": "Banquet Deep freeze",
    "28-C4-EC-A4-9E-23-0B-69": "BLD walkin",
    "28-DD-56-7F-40-24-0B-40": "Pantry Kitchen walkin",
    "28-6A-85-B0-40-24-0B-71": "Bakery Walkin",
    "28-19-03-46-D4-E8-4A-C8": "Bakery deep",

    # Legacy formats (without leading zeros) for backward compatibility
    "28-C9-98-72-40-24-B-DA": "Meat deep freezer",
    "28-86-8C-4C-9E-23-B-36": "Fish Deep Freezer",
    "28-C4-51-F7-40-24-B-19": "Main Store Walk-in",
    "28-64-EE-E4-40-24-B-D5": "Meat Fish Walk-in",
    "28-C2-E3-D4-40-24-B-9F": "Banquet Walk-in",
    "28-19-5F-2C-40-24-B-A0": "Cafeteria Walk-in",
    "28-10-A-8B-9E-23-B-DD": "Garde Walk-in",
    "28-31-AA-EC-40-24-B-FA": "Veg Walk-in",
    "28-37-3F-46-40-24-B-9F": "Service Bar walk-in",
    "28-F2-4E-FF-B1-23-6-FC": "Garbage Area walk-in",
    "28-B5-CD-47-40-24-B-B1": "BLD Fruit Walk-in",
    "28-9F-BD-BB-40-24-B-C6": "Liqour Walk-in",
    "28-95-8F-C0-9E-23-B-B1": "Banquet Deep freeze",
    "28-C4-EC-A4-9E-23-B-69": "BLD walkin",
    "28-DD-56-7F-40-24-B-40": "Pantry Kitchen walkin",
    "28-6A-85-B0-40-24-B-71": "Bakery Walkin",
    "28-19-3-46-D4-E8-4A-C8": "Bakery deep"
}


# --- Database Models ---

class User(db.Model):
    """Represents a user who can log in to the system."""
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Device(db.Model):
    """Represents a physical ESP32 device."""
    id = db.Column(db.Integer, primary_key=True)
    mac_address = db.Column(db.String(17), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=True, default='Unnamed Device')
    last_heartbeat = db.Column(db.DateTime, nullable=True)
    sensors = db.relationship('Sensor', backref='device', lazy=True, cascade="all, delete-orphan")

class Sensor(db.Model):
    """Represents a single DS18B20 sensor."""
    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.Integer, db.ForeignKey('device.id'), nullable=False)
    address = db.Column(db.String(50), unique=True, nullable=False) # e.g., "28-C9-98-72-40-24-B-DA"
    name = db.Column(db.String(100), nullable=False, default='Unnamed Sensor')
    readings = db.relationship('Reading', backref='sensor', lazy=True, cascade="all, delete-orphan")
    thresholds = db.relationship('SensorThreshold', backref='sensor', lazy=True, cascade="all, delete-orphan", uselist=False)

class Reading(db.Model):
    """Represents a single temperature reading from a sensor."""
    id = db.Column(db.Integer, primary_key=True)
    sensor_id = db.Column(db.Integer, db.ForeignKey('sensor.id'), nullable=False)
    temperature = db.Column(db.Float, nullable=False)
    error = db.Column(db.String(200), nullable=True)
    # The timestamp is set by the server to ensure accuracy
    timestamp = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(IST))

class SensorThreshold(db.Model):
    """Represents temperature thresholds for a sensor."""
    id = db.Column(db.Integer, primary_key=True)
    sensor_id = db.Column(db.Integer, db.ForeignKey('sensor.id'), nullable=False, unique=True)
    warning_min = db.Column(db.Float, nullable=False, default=-18.0)  # Warning low temperature
    warning_max = db.Column(db.Float, nullable=False, default=2.0)    # Warning high temperature
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(IST))
    updated_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(IST), onupdate=lambda: datetime.now(IST))


# --- Helper Functions ---

def normalize_sensor_address(address):
    """
    Normalize sensor addresses to handle different ESP32 formats.
    Examples:
    - "28:9F:BD:BB:40:24:B:C6" -> "28-9F-BD-BB-40-24-0B-C6"
    - "28-9f-bd-bb-40-24-b-c6" -> "28-9F-BD-BB-40-24-0B-C6"
    - "28-9F-BD-BB-40-24-0B-C6" -> "28-9F-BD-BB-40-24-0B-C6"
    - "289FBD BB4024BC6" -> "28-9F-BD-BB-40-24-0B-C6" (handles missing separators)
    - "28,9F,BD,BB,40,24,B,C6" -> "28-9F-BD-BB-40-24-0B-C6" (handles commas)
    """
    if not address:
        return address

    # Remove any spaces first
    clean_address = address.replace(' ', '')

    # Handle case where there are no separators (ESP32 might send raw hex)
    if not re.search(r'[-:_,]', clean_address) and len(clean_address) >= 16:
        # Insert separators every 2 characters for raw hex strings
        parts = [clean_address[i:i+2] for i in range(0, len(clean_address), 2)]
        clean_address = '-'.join(parts)

    # Remove any remaining spaces and convert separators to hyphens
    normalized = re.sub(r'[\s:_,]', '-', clean_address).upper()

    # Split into parts
    parts = normalized.split('-')

    # Ensure each part is exactly 2 characters (pad with leading zero if needed)
    normalized_parts = []
    for part in parts:
        if len(part) == 1:
            normalized_parts.append('0' + part)
        elif len(part) == 2:
            normalized_parts.append(part)
        else:
            # If part is longer than 2 chars, try to split it
            if len(part) % 2 == 0:
                # Even length - split into 2-char chunks
                for i in range(0, len(part), 2):
                    normalized_parts.append(part[i:i+2])
            else:
                # Odd length - keep as is (shouldn't happen with DS18B20)
                normalized_parts.append(part)

    return '-'.join(normalized_parts)

def get_friendly_sensor_name(address):
    """
    Get friendly name for sensor, trying multiple address formats for better matching.
    """
    if not address:
        return "Unknown Sensor"

    # Try the address as-is first
    normalized = normalize_sensor_address(address)

    # Check direct match
    if normalized in SENSOR_NAME_MAP:
        return SENSOR_NAME_MAP[normalized]

    # Try variations for better matching
    variations_to_try = [
        normalized,
        # Try without leading zeros in single-digit parts
        '-'.join([part.lstrip('0') or '0' for part in normalized.split('-')]),
        # Try with all parts padded to 2 digits
        '-'.join([part.zfill(2) for part in normalized.split('-')])
    ]

    for variation in variations_to_try:
        if variation in SENSOR_NAME_MAP:
            return SENSOR_NAME_MAP[variation]

    # If no match found, return a generic name
    return f"Sensor {normalized}"

def get_relative_time(timestamp):
    """Convert timestamp to relative time display (e.g., '5 mins ago')"""
    if not timestamp:
        return "Never"

    now = datetime.now(IST)
    if timestamp.tzinfo is None:
        timestamp = IST.localize(timestamp)

    diff = now - timestamp
    total_seconds = int(diff.total_seconds())

    if total_seconds < 60:
        return "Just now"
    elif total_seconds < 300:  # Less than 5 minutes
        mins = total_seconds // 60
        return f"{mins} min{'s' if mins != 1 else ''} ago"
    elif total_seconds < 3600:  # Less than 1 hour
        mins = total_seconds // 60
        return f"{mins} min{'s' if mins != 1 else ''} ago"
    elif total_seconds < 86400:  # Less than 1 day
        hours = total_seconds // 3600
        return f"{hours} hour{'s' if hours != 1 else ''} ago"
    else:
        days = total_seconds // 86400
        return f"{days} day{'s' if days != 1 else ''} ago"

def is_sensor_online(timestamp):
    """Check if sensor is online based on last update (offline if >15 mins)"""
    if not timestamp:
        return False

    now = datetime.now(IST)
    if timestamp.tzinfo is None:
        timestamp = IST.localize(timestamp)

    diff = now - timestamp
    return diff.total_seconds() <= 900  # 15 minutes = 900 seconds

def format_time_nice(timestamp):
    """Convert timestamp to nice format like '7:30 AM' or '2:45 PM'"""
    if not timestamp:
        return "Never"

    now = datetime.now(IST)
    if timestamp.tzinfo is None:
        timestamp = IST.localize(timestamp)

    # If it's today, show just the time
    if timestamp.date() == now.date():
        return timestamp.strftime('%I:%M %p')

    # If it's yesterday, show "Yesterday at 7:30 PM"
    yesterday = now.date() - timedelta(days=1)
    if timestamp.date() == yesterday:
        return f"Yesterday at {timestamp.strftime('%I:%M %p')}"

    # If it's this week, show "Monday at 7:30 PM"
    if (now.date() - timestamp.date()).days <= 7:
        return f"{timestamp.strftime('%A')} at {timestamp.strftime('%I:%M %p')}"

    # Otherwise show full date
    return timestamp.strftime('%B %d at %I:%M %p')

def get_current_time_nice():
    """Get current time in nice format"""
    now = datetime.now(IST)
    return now.strftime('%I:%M %p')

def get_sensor_thresholds(sensor_id):
    """Get temperature thresholds for a sensor, creating defaults if none exist"""
    threshold = SensorThreshold.query.filter_by(sensor_id=sensor_id).first()
    if not threshold:
        # Create default thresholds for the sensor
        threshold = SensorThreshold(sensor_id=sensor_id)
        db.session.add(threshold)
        try:
            db.session.commit()
        except:
            db.session.rollback()
            # If commit fails, return defaults without saving
            return {
                'warning_min': -18.0,
                'warning_max': 2.0
            }

    return {
        'warning_min': threshold.warning_min,
        'warning_max': threshold.warning_max
    }

def get_temperature_status(temperature, sensor_id):
    """Determine temperature status based on sensor-specific thresholds"""
    if temperature is None:
        return 'unknown'

    thresholds = get_sensor_thresholds(sensor_id)

    # Check if temperature is outside warning range
    if temperature < thresholds['warning_min'] or temperature > thresholds['warning_max']:
        return 'warning'

    # Temperature is within normal range
    return 'normal'

# Make helper functions available in templates
@app.context_processor
def utility_processor():
    return dict(
        get_relative_time=get_relative_time,
        is_sensor_online=is_sensor_online,
        format_time_nice=format_time_nice,
        get_current_time_nice=get_current_time_nice,
        get_sensor_thresholds=get_sensor_thresholds,
        get_temperature_status=get_temperature_status
    )

# --- Decorators for Authentication & Authorization ---

def login_required(f):
    """Ensures a user is logged in before accessing a route."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def mac_whitelist_required(f):
    """Decorator to protect API routes, allowing access only to whitelisted MAC addresses."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # We expect the MAC address in the request headers for security.
        mac = request.headers.get('X-MAC-Address')
        if not mac or mac.lower() not in ALLOWED_MAC_ADDRESSES:
            app.logger.warning(f"Unauthorized access attempt from MAC: {mac}")
            return jsonify({'status': 'error', 'message': 'Unauthorized device'}), 403
        
        # Pass the validated MAC address to the route function
        kwargs['mac_address'] = mac.lower()
        return f(*args, **kwargs)
    return decorated_function

# --- API Routes (for ESP32) ---

@app.route('/api/submit', methods=['POST'])
@mac_whitelist_required
def submit_data(mac_address):
    """
    Endpoint for ESP32 devices to submit sensor data.
    Data should be in JSON format.
    Example payload:
    {
      "sensors": [
        {"address": "28-FF-AA-BB-CC-DD", "temperature": 25.5, "error": null},
        {"address": "28-11-22-33-44-55", "temperature": -10.1, "error": "CRC check failed"}
      ]
    }
    """
    data = request.json
    if not data or 'sensors' not in data:
        return jsonify({'status': 'error', 'message': 'Invalid data format'}), 400

    # Find or create the device record based on the whitelisted MAC address
    device = Device.query.filter_by(mac_address=mac_address).first()
    if not device:
        device = Device(mac_address=mac_address)
        db.session.add(device)
    
    # Update the device's last heartbeat to now
    device.last_heartbeat = datetime.now(IST)

    for sensor_data in data['sensors']:
        sensor_address = sensor_data.get('address')
        if not sensor_address:
            continue # Skip if sensor address is missing

        # Use robust address normalization
        normalized_address = normalize_sensor_address(sensor_address)
        temperature = sensor_data.get('temperature')

        # Find existing sensor using smart matching
        sensor = Sensor.query.filter_by(address=normalized_address).first()

        # If not found with exact match, try to find similar sensors (handle format variations)
        if not sensor:
            # Try to find sensor with similar address pattern (same core address, different format)
            core_parts = normalized_address.split('-')
            if len(core_parts) >= 6:  # DS18B20 addresses should have at least 6 parts
                # Create search patterns for variations - use first few parts as identifier
                pattern_parts = min(4, len(core_parts))
                search_pattern = '-'.join(core_parts[:pattern_parts]) + '-%'

                similar_sensors = Sensor.query.filter(
                    Sensor.address.like(search_pattern)
                ).all()

                for similar_sensor in similar_sensors:
                    similar_parts = similar_sensor.address.split('-')
                    # Check if it's the same sensor with different padding/formatting
                    if len(similar_parts) == len(core_parts):
                        # Compare each part ignoring leading zeros
                        is_match = True
                        for p1, p2 in zip(core_parts, similar_parts):
                            # Remove leading zeros for comparison
                            clean_p1 = p1.lstrip('0') or '0'
                            clean_p2 = p2.lstrip('0') or '0'
                            if clean_p1.upper() != clean_p2.upper():
                                is_match = False
                                break

                        if is_match:
                            # Update the existing sensor address to the new normalized format if needed
                            if similar_sensor.address != normalized_address:
                                app.logger.info(f"Updating sensor address from {similar_sensor.address} to {normalized_address}")
                                similar_sensor.address = normalized_address
                            sensor = similar_sensor
                            break

        if not sensor:
            # Create new sensor if no match found
            friendly_name = get_friendly_sensor_name(normalized_address)
            sensor = Sensor(address=normalized_address, device_id=device.id, name=friendly_name)
            db.session.add(sensor)
            # We need to commit here to get the new sensor's ID if it's new
            # A flush would also work and is slightly more efficient
            db.session.flush()

        # Add the new reading if temperature is valid
        if temperature is not None:
            new_reading = Reading(
                sensor_id=sensor.id,
                temperature=temperature,
                error=sensor_data.get('error')
            )
            db.session.add(new_reading)

    try:
        db.session.commit()
        return jsonify({'status': 'success', 'message': 'Data received'}), 201
    except Exception as e:
        db.session.rollback()
        app.logger.error(f"Database error on data submission: {e}")
        return jsonify({'status': 'error', 'message': 'Database error'}), 500

@app.route('/api/export-data')
@login_required
def export_data():
    """
    Export sensor data as CSV with date range and frequency filtering.
    Query parameters:
    - sensor_id: ID of the sensor to export data for
    - start_date: Start datetime in ISO format (YYYY-MM-DDTHH:MM)
    - end_date: End datetime in ISO format (YYYY-MM-DDTHH:MM)
    - frequency: Data frequency ('realtime', '5min', '15min', '1hour', '1day')
    """
    try:
        # Get parameters
        sensor_id = request.args.get('sensor_id', type=int)
        start_date_str = request.args.get('start_date')
        end_date_str = request.args.get('end_date')
        frequency = request.args.get('frequency', 'realtime')

        # Validate parameters
        if not sensor_id or not start_date_str or not end_date_str:
            return jsonify({'error': 'Missing required parameters'}), 400

        # Parse dates and convert to IST
        start_date = datetime.fromisoformat(start_date_str.replace('T', ' '))
        end_date = datetime.fromisoformat(end_date_str.replace('T', ' '))

        # Convert to IST timezone
        start_date_ist = IST.localize(start_date) if start_date.tzinfo is None else start_date.astimezone(IST)
        end_date_ist = IST.localize(end_date) if end_date.tzinfo is None else end_date.astimezone(IST)

        # Validate sensor exists
        sensor = Sensor.query.get_or_404(sensor_id)

        # Base query for readings within date range
        base_query = Reading.query.filter(
            Reading.sensor_id == sensor_id,
            Reading.timestamp >= start_date_ist,
            Reading.timestamp <= end_date_ist
        )

        # Apply frequency filtering/aggregation
        if frequency == 'realtime':
            # Get all readings
            readings = base_query.order_by(Reading.timestamp.asc()).all()
            export_data = [(r.timestamp, r.temperature) for r in readings]

        elif frequency in ['5min', '15min', '1hour', '1day']:
            # Define time intervals
            interval_minutes = {
                '5min': 5,
                '15min': 15,
                '1hour': 60,
                '1day': 1440  # 24 * 60
            }

            minutes = interval_minutes[frequency]

            # For aggregated data, we'll get average temperatures for each interval
            # Using raw SQL for better time interval handling
            if frequency == '1day':
                # For daily data, group by date
                sql_query = """
                SELECT
                    DATE(timestamp) as date_group,
                    AVG(temperature) as avg_temp,
                    MIN(temperature) as min_temp,
                    MAX(temperature) as max_temp,
                    COUNT(*) as reading_count
                FROM reading
                WHERE sensor_id = :sensor_id
                AND timestamp >= :start_date
                AND timestamp <= :end_date
                AND temperature IS NOT NULL
                GROUP BY DATE(timestamp)
                ORDER BY date_group
                """
                result = db.session.execute(sql_query, {
                    'sensor_id': sensor_id,
                    'start_date': start_date_ist,
                    'end_date': end_date_ist
                }).fetchall()

                export_data = []
                for row in result:
                    # For daily data, use noon of that day as timestamp
                    date_str = str(row[0]) + ' 12:00:00'
                    timestamp = datetime.strptime(date_str, '%Y-%m-%d %H:%M:%S')
                    timestamp_ist = IST.localize(timestamp)
                    export_data.append((
                        timestamp_ist,
                        round(row[1], 2)  # avg_temp
                    ))
            else:
                # For minute/hour intervals, use time-based grouping
                # This is a simplified approach - getting readings at regular intervals
                current_time = start_date_ist
                export_data = []

                while current_time <= end_date_ist:
                    next_time = current_time + timedelta(minutes=minutes)

                    # Get average temperature for this interval
                    interval_readings = Reading.query.filter(
                        Reading.sensor_id == sensor_id,
                        Reading.timestamp >= current_time,
                        Reading.timestamp < next_time,
                        Reading.temperature.isnot(None)
                    ).all()

                    if interval_readings:
                        temps = [r.temperature for r in interval_readings]
                        avg_temp = sum(temps) / len(temps)
                        export_data.append((
                            current_time,
                            round(avg_temp, 2)
                        ))

                    current_time = next_time
        else:
            return jsonify({'error': 'Invalid frequency parameter'}), 400

        # Generate CSV content
        output = io.StringIO()
        writer = csv.writer(output)

        # Write headers
        writer.writerow(['Timestamp', 'Temperature (°C)'])

        # Write data rows
        for timestamp, temperature in export_data:
            formatted_timestamp = timestamp.strftime('%Y-%m-%d %H:%M:%S %Z')
            temp_str = f"{temperature:.2f}" if temperature is not None else "N/A"
            writer.writerow([formatted_timestamp, temp_str])

        # Create response
        csv_content = output.getvalue()
        output.close()

        # Generate filename
        filename = f"{sensor.name}_{frequency}_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}.csv"
        filename = re.sub(r'[^\w\-_.]', '_', filename)  # Clean filename

        response = Response(
            csv_content,
            mimetype='text/csv',
            headers={'Content-Disposition': f'attachment; filename="{filename}"'}
        )

        return response

    except ValueError as e:
        return jsonify({'error': f'Invalid date format: {str(e)}'}), 400
    except Exception as e:
        app.logger.error(f"Error exporting data: {e}")
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/api/sensor/<int:sensor_id>/thresholds', methods=['GET', 'POST'])
@login_required
def sensor_thresholds(sensor_id):
    """
    GET: Retrieve current thresholds for a sensor
    POST: Update thresholds for a sensor
    """
    # Validate sensor exists
    sensor = Sensor.query.get_or_404(sensor_id)

    if request.method == 'GET':
        thresholds = get_sensor_thresholds(sensor_id)
        return jsonify(thresholds)

    elif request.method == 'POST':
        try:
            data = request.json
            if not data:
                return jsonify({'error': 'No data provided'}), 400

            # Validate required fields
            required_fields = ['warning_min', 'warning_max']
            for field in required_fields:
                if field not in data:
                    return jsonify({'error': f'Missing required field: {field}'}), 400

            # Validate temperature values
            warning_min = float(data['warning_min'])
            warning_max = float(data['warning_max'])

            # Logical validation
            if warning_min >= warning_max:
                return jsonify({'error': 'Warning minimum must be less than warning maximum'}), 400

            # Find or create threshold record
            threshold = SensorThreshold.query.filter_by(sensor_id=sensor_id).first()
            if not threshold:
                threshold = SensorThreshold(sensor_id=sensor_id)
                db.session.add(threshold)

            # Update threshold values
            threshold.warning_min = warning_min
            threshold.warning_max = warning_max
            threshold.updated_at = datetime.now(IST)

            db.session.commit()

            return jsonify({
                'status': 'success',
                'message': 'Thresholds updated successfully',
                'thresholds': {
                    'warning_min': threshold.warning_min,
                    'warning_max': threshold.warning_max
                }
            })

        except ValueError as e:
            return jsonify({'error': 'Invalid number format'}), 400
        except Exception as e:
            db.session.rollback()
            app.logger.error(f"Error updating thresholds: {e}")
            return jsonify({'error': 'Failed to update thresholds'}), 500


# --- Web Application Routes (for Users) ---

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Handles user login."""
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            session['user_id'] = user.id
            session['username'] = user.username
            flash('Logged in successfully!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password.', 'danger')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    """Handles user logout."""
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

@app.route('/')
@login_required
def dashboard():
    """Displays the main overview dashboard with 24-hour stats."""
    now = datetime.now(IST)
    twenty_four_hours_ago = now - timedelta(hours=24)

    # Subquery to get the latest reading for each sensor
    latest_reading_subquery = db.session.query(
        Reading.sensor_id,
        func.max(Reading.timestamp).label('latest_timestamp')
    ).group_by(Reading.sensor_id).subquery()

    # Subquery to get 24-hour stats for each sensor
    stats_24h_subquery = db.session.query(
        Reading.sensor_id,
        func.avg(Reading.temperature).label('avg_24h'),
        func.min(Reading.temperature).label('min_24h'),
        func.max(Reading.temperature).label('max_24h')
    ).filter(Reading.timestamp >= twenty_four_hours_ago).group_by(Reading.sensor_id).subquery()

    # Main query to combine all information
    # We only show sensors that have sent data.
    sensors_data = db.session.query(
        Sensor.id,
        Sensor.name,
        Reading.temperature.label('live_temp'),
        Reading.timestamp.label('last_update'),
        stats_24h_subquery.c.avg_24h,
        stats_24h_subquery.c.min_24h,
        stats_24h_subquery.c.max_24h
    ).join(
        latest_reading_subquery, Sensor.id == latest_reading_subquery.c.sensor_id
    ).join(
        Reading, (Sensor.id == Reading.sensor_id) & (Reading.timestamp == latest_reading_subquery.c.latest_timestamp)
    ).outerjoin(
        stats_24h_subquery, Sensor.id == stats_24h_subquery.c.sensor_id
    ).order_by(Sensor.name).all()

    return render_template('dashboard.html', sensors=sensors_data, current_time=now.strftime('%B %d, %Y at %I:%M %p'))

@app.route('/sensor/<int:sensor_id>')
@login_required
def sensor_details(sensor_id):
    """Displays a detailed view for a single sensor."""
    sensor = Sensor.query.get_or_404(sensor_id)

    # Get the latest reading for "live" data
    latest_reading = Reading.query.filter_by(sensor_id=sensor_id).order_by(Reading.timestamp.desc()).first()

    # Get sensor thresholds
    thresholds = get_sensor_thresholds(sensor_id)

    # Fetch readings for the last 24 hours for the chart
    twenty_four_hours_ago = datetime.now(IST) - timedelta(hours=24)
    readings = Reading.query.filter(
        Reading.sensor_id == sensor_id,
        Reading.timestamp >= twenty_four_hours_ago
    ).order_by(Reading.timestamp.asc()).all()

    # Calculate stats from the 24h readings
    stats = { 'min': None, 'max': None, 'avg': None }
    if readings:
        temps = [r.temperature for r in readings if r.temperature is not None]
        if temps:
            stats['min'] = min(temps)
            stats['max'] = max(temps)
            stats['avg'] = round(sum(temps) / len(temps), 2)

    # Prepare data for the chart
    chart_data = {
        "labels": [r.timestamp.strftime('%H:%M') for r in readings],
        "data": [r.temperature for r in readings]
    }

    return render_template(
        'detail.html',
        sensor=sensor,
        stats=stats,
        latest_reading=latest_reading,
        chart_data=json.dumps(chart_data),
        thresholds=thresholds
    )


# --- Command-Line Interface Commands ---

@app.cli.command('init-db')
def init_db_command():
    """Creates the database tables from the models."""
    db.create_all()
    print('Initialized the database.')
    # Create a default user if one doesn't exist
    if not User.query.filter_by(username='Tajhorizon').first():
        admin_user = User(username='Tajhorizon')
        admin_user.set_password('Cool2814')
        db.session.add(admin_user)
        db.session.commit()
        print('Created default user "Tajhorizon" with password "Cool2814".')

@app.cli.command('update-db')
def update_db_command():
    """Updates the database schema to include new tables."""
    try:
        db.create_all()
        print('Database schema updated successfully.')
        print('New SensorThreshold table created.')
    except Exception as e:
        print(f'Error updating database: {e}')

@app.cli.command('update-user')
def update_user_command():
    """Updates existing user credentials to new defaults."""
    try:
        # Delete old admin user if exists
        old_user = User.query.filter_by(username='admin').first()
        if old_user:
            db.session.delete(old_user)

        # Create or update Tajhorizon user
        user = User.query.filter_by(username='Tajhorizon').first()
        if user:
            user.set_password('Cool2814')
            print('Updated existing user "Tajhorizon" password.')
        else:
            user = User(username='Tajhorizon')
            user.set_password('Cool2814')
            db.session.add(user)
            print('Created new user "Tajhorizon" with password "Cool2814".')

        db.session.commit()
        print('User credentials updated successfully.')
    except Exception as e:
        db.session.rollback()
        print(f'Error updating user: {e}')

@app.cli.command('clear-data')
def clear_data_command():
    """Clears all sensor data while preserving user accounts and database structure."""
    try:
        # Clear all readings first (due to foreign key constraints)
        reading_count = Reading.query.count()
        Reading.query.delete()
        print(f'Deleted {reading_count} temperature readings.')

        # Clear sensor thresholds
        threshold_count = SensorThreshold.query.count()
        SensorThreshold.query.delete()
        print(f'Deleted {threshold_count} sensor thresholds.')

        # Clear sensors
        sensor_count = Sensor.query.count()
        Sensor.query.delete()
        print(f'Deleted {sensor_count} sensors.')

        # Clear devices
        device_count = Device.query.count()
        Device.query.delete()
        print(f'Deleted {device_count} devices.')

        db.session.commit()
        print('All sensor data cleared successfully. Database is ready for production data.')
        print('User accounts preserved.')
    except Exception as e:
        db.session.rollback()
        print(f'Error clearing data: {e}')


# --- HTML Templates are now in the 'templates' folder ---


if __name__ == '__main__':
    # To run the app:
    # 1. Open your terminal in the same directory as this file.
    # 2. Run 'flask init-db' to create the database and default user.
    # 3. Run 'flask run' to start the development server.
    app.run(host='0.0.0.0', port=5000, debug=True)

