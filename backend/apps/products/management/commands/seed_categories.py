from django.core.management.base import BaseCommand

from apps.products.models import Category

CATEGORIES = {
    "Electronics": ["Mobiles", "Laptops", "Headphones", "Cameras"],
    "Fashion": ["Men's Clothing", "Women's Clothing", "Footwear", "Watches"],
    "Home & Kitchen": ["Furniture", "Cookware", "Home Decor"],
    "Beauty & Personal Care": ["Skincare", "Haircare", "Grooming"],
    "Books & Stationery": ["Books", "Stationery"],
    "Sports & Fitness": ["Gym Equipment", "Outdoor Sports"],
}


class Command(BaseCommand):
    help = "Creates a starter set of categories (safe to run more than once)."

    def handle(self, *args, **options):
        created = 0
        for parent_name, children in CATEGORIES.items():
            parent, was_created = Category.objects.get_or_create(name=parent_name, parent=None)
            created += was_created
            for child_name in children:
                _, was_created = Category.objects.get_or_create(name=child_name, parent=parent)
                created += was_created
        self.stdout.write(self.style.SUCCESS(f"Done. {created} new categories created."))
