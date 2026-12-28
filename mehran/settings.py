"""Mehran Prints ERP – Django settings.

Development: SQLite and local media, nothing to set.
Live (Vercel): set DATABASE_URL (Neon), DJANGO_SECRET_KEY and CLOUDINARY_URL. See README "Going live".
"""
import os
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# .env.live (never committed) holds the live DATABASE_URL, DJANGO_SECRET_KEY and CLOUDINARY_URL. It is read only
# when MEHRAN_LIVE=1 is set, e.g. `MEHRAN_LIVE=1 .venv/bin/python manage.py migrate`, so local work never
# touches the live database by accident.
_env = BASE_DIR / ".env.live"
if os.environ.get("MEHRAN_LIVE") == "1" and _env.exists():
    for _line in _env.read_text().splitlines():
        _k, _sep, _v = _line.strip().partition("=")
        if _sep and not _k.startswith("#"):
            os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))

ON_VERCEL = bool(os.environ.get("VERCEL"))
DEBUG = os.environ.get("DJANGO_DEBUG", "0" if ON_VERCEL else "1") == "1"
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or ("dev-only-change-me-mehran-prints" if DEBUG else "")
if not SECRET_KEY:
    raise RuntimeError("Set DJANGO_SECRET_KEY (it also protects the saved PINs – never change it once live).")
ALLOWED_HOSTS = [h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "*").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [o.strip() for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()]
if ON_VERCEL:
    CSRF_TRUSTED_ORIGINS += ["https://*.vercel.app"]
    for _host in (os.environ.get("VERCEL_PROJECT_PRODUCTION_URL"), os.environ.get("VERCEL_URL")):
        if _host:
            CSRF_TRUSTED_ORIGINS.append(f"https://{_host}")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "erp",
    "website",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "erp.middleware.IdleTimeoutMiddleware",
    "erp.middleware.UploadProblemMiddleware",
]

ROOT_URLCONF = "mehran.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "erp.context_processors.erp_globals",
            ],
        },
    },
]

WSGI_APPLICATION = "mehran.wsgi.application"

if os.environ.get("DATABASE_URL"):
    import dj_database_url

    # Neon: use the pooled connection string. Each serverless request opens a short connection.
    DATABASES = {"default": dj_database_url.parse(os.environ["DATABASE_URL"], conn_max_age=0, conn_health_checks=False)}
    DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True  # required behind Neon's PgBouncer pooler
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

# A request that fails half-way saves nothing (e.g. an enquiry without its designs when a photo upload fails).
DATABASES["default"]["ATOMIC_REQUESTS"] = True

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Karachi"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
# Hero video on the homepage: a full URL (e.g. Cloudinary) – or leave unset to use static/website/video/hero.mp4
SITE_HERO_VIDEO = os.environ.get("SITE_HERO_VIDEO", "")
STATIC_ROOT = BASE_DIR / "staticfiles"  # Vercel runs collectstatic and serves these from its CDN
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

# Uploaded photos (artwork, slips, bills, bank QR): Cloudinary when CLOUDINARY_URL is set, else the media folder.
# Forgive the usual paste mistakes (the whole "CLOUDINARY_URL=..." line, quotes, spaces) before the cloudinary
# library reads it – a bad value there makes every photo upload crash.
_cu = os.environ.get("CLOUDINARY_URL", "").strip().strip("'\"").strip()
if _cu.upper().startswith("CLOUDINARY_URL="):
    _cu = _cu.split("=", 1)[1].strip().strip("'\"").strip()
CLOUDINARY_PROBLEM = ""
if _cu and not (re.fullmatch(r"cloudinary://[^:@\s/]+:[^@\s]+@[\w-]+", _cu) and "<" not in _cu):
    CLOUDINARY_PROBLEM = ("CLOUDINARY_URL is not in the form cloudinary://API_KEY:API_SECRET@CLOUD_NAME. "
                          "Copy the 'API environment variable' from the Cloudinary dashboard (without the "
                          "'CLOUDINARY_URL=' part or any <placeholders>), save it in Vercel → Settings → "
                          "Environment Variables, then redeploy.")
    os.environ.pop("CLOUDINARY_URL", None)  # keeps the cloudinary library from crashing on import
elif _cu:
    os.environ["CLOUDINARY_URL"] = _cu
STORAGES = {
    "default": {"BACKEND": "erp.storage.CloudinaryStorage" if (_cu or ON_VERCEL)
                else "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
CLOUDINARY_FOLDER = os.environ.get("CLOUDINARY_FOLDER", "mehran-prints")
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024  # Vercel refuses requests over 4.5 MB anyway; phones shrink photos first

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "same-origin"

LOGGING = {  # errors go to the Vercel function logs
    "version": 1, "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
}

LOGIN_URL = "login"

# Kiosk goes to sleep (and signs the user out) after this many idle seconds
KIOSK_IDLE_SECONDS = int(os.environ.get("KIOSK_IDLE_SECONDS", "120"))
# Manager web pages sign out after 30 idle minutes
WEB_IDLE_SECONDS = int(os.environ.get("WEB_IDLE_SECONDS", "1800"))

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
