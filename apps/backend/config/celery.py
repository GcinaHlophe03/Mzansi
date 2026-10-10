import os

from celery import Celery


os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "config.settings.development",
)


app = Celery(
    "mzansi"
)


app.config_from_object(
    "django.conf:settings",
    namespace="CELERY",
)


# Explicitly import task modules that must always
# be registered with the worker.
app.conf.imports = (
    "apps.analytics.tasks",
    "apps.saved_items.tasks",
)


# Continue discovering tasks.py modules from
# installed Django applications.
app.autodiscover_tasks()


@app.task(
    bind=True,
    name="mzansi.debug_task",
)
def debug_task(
    self,
):
    return {
        "task_id": self.request.id,
        "status": "Celery is working",
    }