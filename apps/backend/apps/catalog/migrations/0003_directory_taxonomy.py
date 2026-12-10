from django.db import migrations
from django.utils.text import slugify


DIRECTORY = {
    "Food & Dining": ["Restaurants", "Cafés", "Bakeries", "Catering", "Takeaways", "Shisa Nyama", "Food Trucks"],
    "Home Services": ["Plumbing", "Electrical", "Cleaning", "Solar & Inverters", "Landscaping", "Painting", "Pest Control"],
    "Beauty & Wellness": ["Hair Salons", "Barbers", "Braiding", "Nails", "Spas", "Makeup"],
    "Automotive": ["Mechanics", "Car Wash & Detailing", "Auto Parts", "Tyres", "Panel Beaters", "Roadside Assistance"],
    "Technology": ["Computer Repair", "Mobile Phone Repair", "IT Support", "Web Design", "Electronics"],
    "Health": ["Clinics", "Dentists", "Optometrists", "Pharmacies", "Physiotherapy", "Counselling"],
    "Fashion & Retail": ["Clothing", "Footwear", "Accessories", "Gifts", "Tailoring", "Furniture"],
    "Education": ["Tutoring", "Early Learning", "Language Schools", "Skills Training", "Music Lessons"],
    "Professional Services": ["Accounting & Tax", "Legal Services", "Bookkeeping", "Consulting", "Insurance", "Marketing"],
    "Construction & Trades": ["Builders", "Roofing", "Welding", "Tiling", "Carpentry"],
    "Property": ["Estate Agents", "Property Management", "Property Inspections"],
    "Events & Entertainment": ["Event Planners", "Venues", "DJs", "Photography", "Decor & Hire"],
    "Travel & Hospitality": ["Guesthouses", "Hotels", "Tour Operators", "Travel Agents"],
    "Transport & Logistics": ["Couriers", "Moving Services", "Shuttles", "Freight"],
    "Arts & Creative": ["Design Studios", "Art Galleries", "Craft Makers", "Printing"],
    "Agriculture & Food Supply": ["Farm Stalls", "Growers", "Agricultural Supplies"],
    "Pets & Animals": ["Pet Grooming", "Pet Supplies", "Boarding", "Veterinarians"],
    "Sport & Fitness": ["Gyms", "Personal Trainers", "Yoga & Pilates", "Sports Clubs"],
    "Community & Nonprofits": ["Community Centres", "Charities", "Cooperatives"],
    "Manufacturing & Wholesale": ["Packaging", "Textile Manufacturing", "Industrial Supplies"],
}


def seed_taxonomy(apps, schema_editor):
    Category = apps.get_model("catalog", "Category")
    rows = Category.objects.using(schema_editor.connection.alias)
    for index, (name, children) in enumerate(DIRECTORY.items(), start=1):
        slug = slugify(name)
        root, _ = rows.get_or_create(slug=slug, defaults={"name": name, "sort_order": index * 10})
        for child_index, child in enumerate(children, start=1):
            rows.get_or_create(
                slug=f"{slug}-{slugify(child)}",
                defaults={"name": child, "parent": root, "sort_order": child_index * 10},
            )


class Migration(migrations.Migration):
    dependencies = [("catalog", "0002_directory_categories")]
    operations = [migrations.RunPython(seed_taxonomy, migrations.RunPython.noop)]
