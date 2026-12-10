from django.db import migrations
from django.db.models import Q, Value
from django.db.models.functions import Concat


TEST_NAMES = (
    "City Wok",
    "Paddy's Pub",
    "Paddy’s Pub",
    "Balance Sheet Accounting LLC",
    "Koffee Hause",
    "Surf Riders",
    "Umgeni Craft & Packaging",
    "Umgeni Craft & Packaging (Pty) Ltd",
)


def label_test_businesses(apps, schema_editor):
    stores = apps.get_model("stores", "Store").objects.using(schema_editor.connection.alias)
    matches = Q()
    for name in TEST_NAMES:
        matches |= Q(name__iexact=name)
    stores.filter(matches).update(name=Concat(Value("Test business — "), "name"))


class Migration(migrations.Migration):
    dependencies = [("stores", "0014_store_directory_authorized_at")]
    operations = [migrations.RunPython(label_test_businesses, migrations.RunPython.noop)]
