"""
WSGI entry point for Coolking Taj Temperature Monitoring System
This file is used by Gunicorn to run the application in production
"""

import os
import sys

# Add the current directory to the Python path
sys.path.insert(0, os.path.dirname(__file__))

from app import app

# Initialize the database tables if they don't exist
with app.app_context():
    from app import db
    db.create_all()

    # Create default user if none exists
    from app import User
    if not User.query.filter_by(username='Tajhorizon').first():
        admin_user = User(username='Tajhorizon')
        admin_user.set_password('Cool2814')
        db.session.add(admin_user)
        db.session.commit()
        print('Created default user "Tajhorizon" for production.')

if __name__ == "__main__":
    app.run()