"""
Configuration settings for Coolking Taj Temperature Monitoring System
"""
import os
from datetime import timedelta

class Config:
    """Base configuration."""
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'a-very-secret-key-change-in-production'
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Security settings
    PERMANENT_SESSION_LIFETIME = timedelta(hours=24)
    SESSION_COOKIE_SECURE = True  # Only send cookies over HTTPS
    SESSION_COOKIE_HTTPONLY = True  # Prevent XSS attacks
    SESSION_COOKIE_SAMESITE = 'Lax'

    @staticmethod
    def init_app(app):
        pass

class DevelopmentConfig(Config):
    """Development configuration."""
    DEBUG = True
    database_path = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'monitoring_dev.db')
    SQLALCHEMY_DATABASE_URI = f'sqlite:///{database_path}'
    SESSION_COOKIE_SECURE = False  # Allow HTTP in development

class ProductionConfig(Config):
    """Production configuration."""
    DEBUG = False
    database_path = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'monitoring.db')
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or f'sqlite:///{database_path}'

    # Additional security headers
    PREFERRED_URL_SCHEME = 'https'

class TestingConfig(Config):
    """Testing configuration."""
    TESTING = True
    WTF_CSRF_ENABLED = False
    database_path = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'monitoring_test.db')
    SQLALCHEMY_DATABASE_URI = f'sqlite:///{database_path}'
    SESSION_COOKIE_SECURE = False

config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}