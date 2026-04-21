"""
Configuration Settings for Spa Management System
"""
import os
from datetime import timedelta


class Config:
    # App
    SECRET_KEY = os.environ.get('SECRET_KEY', 'spa-secret-key-change-in-production-2024')
    DEBUG = os.environ.get('DEBUG', 'True') == 'True'
    
    # Database
    DATABASE_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'database', 'spa.db')
    
    # Session
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
    SESSION_COOKIE_SECURE = False  # Set True in production with HTTPS
    
    # AI Chatbot (Anthropic Claude API)
    ANTHROPIC_API_KEY = os.environ.get('ANTHROPIC_API_KEY', 'YOUR_ANTHROPIC_API_KEY_HERE')
    AI_MODEL = 'claude-sonnet-4-20250514'
    MAX_TOKENS = 1024
    
    # Business Settings
    SPA_NAME = "Lotus Spa & Wellness"
    SPA_PHONE = "0901 234 567"
    SPA_EMAIL = "info@lotusspa.vn"
    SPA_ADDRESS = "123 Nguyễn Huệ, Quận 1, TP.HCM"
    WORKING_HOURS_START = "08:00"
    WORKING_HOURS_END = "21:00"
    BOOKING_INTERVAL = 30  # minutes
    
    # Pagination
    ITEMS_PER_PAGE = 10
