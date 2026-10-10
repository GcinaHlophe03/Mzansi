from .base import *


DEBUG = True


ALLOWED_HOSTS = [
    "localhost",
    "127.0.0.1",
]


CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:5173",
    "http://localhost:8081",
]


EMAIL_BACKEND = (
    "django.core.mail.backends.console.EmailBackend"
)

EMAIL_BACKEND = (
    "django.core.mail.backends.console."
    "EmailBackend"
)