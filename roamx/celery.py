# roamx/celery.py
import os
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'roamx.settings')

app = Celery('roamx')

# Load settings from Django settings, prefixed with CELERY_
app.config_from_object('django.conf:settings', namespace='CELERY')

# Autodiscover tasks from all apps in INSTALLED_APPS
app.autodiscover_tasks()

# Example: Periodic task schedule
app.conf.beat_schedule = {
    'expire_package_promotions_every_hour': {
        'task': 'travel.tasks.expire_package_promotions',
        'schedule': crontab(minute=0, hour='*'),  # every hour
    },
}
