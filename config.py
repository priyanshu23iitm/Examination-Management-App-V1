import os

# Base directory path
BASE_DIR = os.path.abspath(os.path.dirname(__file__))

class Config:
    # Secret key for session management and flash messages
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'emp-secret-key-2026-secure'
    
    # SQLite database path inside the instance folder
    SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(BASE_DIR, 'instance', 'emp.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False