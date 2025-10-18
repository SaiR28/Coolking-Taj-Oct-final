#!/usr/bin/env python3
"""
Production startup script for Coolking Taj Temperature Monitoring System
This script starts the application using Gunicorn with production settings
"""

import os
import sys
import subprocess

def start_gunicorn():
    """Start the application using Gunicorn"""
    try:
        # Ensure logs directory exists
        if not os.path.exists('logs'):
            os.makedirs('logs')
            print('Created logs directory.')

        # Start Gunicorn with configuration
        cmd = [
            'gunicorn',
            '--config', 'gunicorn.conf.py',
            'wsgi:app'
        ]

        print('Starting Coolking Taj Monitoring System with Gunicorn...')
        print('Configuration: gunicorn.conf.py')
        print('WSGI module: wsgi:app')
        print('Access logs: logs/gunicorn_access.log')
        print('Error logs: logs/gunicorn_error.log')
        print('Press Ctrl+C to stop the server')
        print('-' * 50)

        # Execute Gunicorn
        subprocess.run(cmd, check=True)

    except subprocess.CalledProcessError as e:
        print(f'Error starting Gunicorn: {e}')
        return 1
    except KeyboardInterrupt:
        print('\nShutting down server...')
        return 0
    except Exception as e:
        print(f'Unexpected error: {e}')
        return 1

if __name__ == '__main__':
    sys.exit(start_gunicorn())