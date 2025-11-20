from __future__ import absolute_import, unicode_literals
from celery import Celery
import os


#default settings module for 'celery' program
os.environ.setdefault('DJANGO_SETTINGS_MODULE','User.settings')

app=Celery('User')

#load settings from django settings module
app.config_from_object('django.conf:settings',namespace='CELERY')

#autodiscover tasks from all registered apps
app.autodiscover_tasks()

@app.task(bind=True)
def debug_task(self):
    print(f'Request: {self.request!r}')