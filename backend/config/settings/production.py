from .base import *  # noqa: F403

DEBUG = False
if SECRET_KEY == "development-only-secret-key-change-before-sharing":
    raise RuntimeError("SECRET_KEY must be set for production")
if not ALLOWED_HOSTS:
    raise RuntimeError("ALLOWED_HOSTS must be set for production")
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
