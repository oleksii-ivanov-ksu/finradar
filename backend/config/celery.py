"""Celery application. Loaded by ``config/__init__.py`` so Django picks it up."""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

app = Celery("finradar")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
