import os

from django.core.management.utils import get_random_secret_key


def _env_flag(name):
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


# Ephemeral key: restart invalidates sessions, so no credential ever lives in the repo.
SECRET_KEY = os.environ.get("REPLAY_SECRET_KEY") or get_random_secret_key()
DEBUG = _env_flag("REPLAY_DEBUG")
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]


from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
WEB = BASE / "artifacts/web"
REPLAY_ROOT = BASE / "storage/replay"
INSTALLED_APPS = ["django.contrib.contenttypes", "django.contrib.auth",
                  "django.contrib.sessions", "studio"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True}]
LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = LOGOUT_REDIRECT_URL = "/"
ROOT_URLCONF = "config.urls"
DATABASES = {"default": {
    "ENGINE": "django.db.backends.sqlite3",
    "NAME": BASE / "studio.sqlite3",
    "TEST": {"NAME": ":memory:"},
    "OPTIONS": {"transaction_mode": "IMMEDIATE", "timeout": 10},
}}
USE_TZ = True
LANGUAGE_CODE = "zh-hans"
OFFLINE_ROOT = BASE / "storage/offline"

# The web service can recheck registered inputs, never browse an arbitrary path.
OFFLINE_ASSET_ROOTS = {
    "input": BASE.parent / "remote_backup/input",
    "output": BASE.parent / "remote_backup/output",
    "pilot": BASE.parent / "colab/pilot_out",
}
