from .base import *  # noqa: F403

# DRF's scoped throttles use Django's default cache. Keep counters shared by
# Gunicorn workers and across backend replicas instead of per-process memory.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": env("REDIS_CACHE_URL", default="redis://redis:6379/2"),
        "KEY_PREFIX": "aerodk-production",
    },
}

DEBUG = False
if not env("SECRET_KEY", default="").strip() or SECRET_KEY.lower().startswith("replace-me"):
    raise RuntimeError("Set a unique SECRET_KEY before starting production.")
if not env.list("ALLOWED_HOSTS", default=[]):
    raise RuntimeError("Set ALLOWED_HOSTS to the production hostnames.")
database_url = env("DATABASE_URL", default="")
if not database_url.startswith(("postgres://", "postgresql://")) or "REPLACE-ME" in database_url.upper():
    raise RuntimeError("Set DATABASE_URL to the production PostgreSQL database.")

MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")
STATIC_ROOT = BASE_DIR.parent / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

SECURE_SSL_REDIRECT = True
SECURE_REDIRECT_EXEMPT = [r"^api/", r"^health/"]
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=31_536_000)
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = False
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
X_FRAME_OPTIONS = "DENY"
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])
