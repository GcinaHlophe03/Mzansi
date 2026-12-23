from django.db import migrations


CATEGORIES = [
    ("food-dining", "Food & Dining", "Restaurants, cafés, bakeries and catering."),
    ("home-services", "Home Services", "Repairs, cleaning, plumbing and electrical work."),
    ("beauty-wellness", "Beauty & Wellness", "Salons, barbers, spas and personal care."),
    ("automotive", "Automotive", "Mechanics, detailing, parts and vehicle services."),
    ("technology", "Technology", "Electronics, repairs, IT and digital services."),
    ("health", "Health", "Clinics, practitioners and health services."),
    ("fashion-retail", "Fashion & Retail", "Clothing, gifts and independent shops."),
    ("education", "Education", "Tutors, training and learning centres."),
    ("professional-services", "Professional Services", "Accounting, legal and business support."),
]


def add_categories(apps, schema_editor):
    Category = apps.get_model("catalog", "Category")
    for index, (slug, name, description) in enumerate(CATEGORIES, start=1):
        Category.objects.using(schema_editor.connection.alias).get_or_create(
            slug=slug,
            defaults={"name": name, "description": description, "sort_order": index * 10},
        )


class Migration(migrations.Migration):
    dependencies = [("catalog", "0001_initial")]
    operations = [migrations.RunPython(add_categories, migrations.RunPython.noop)]
