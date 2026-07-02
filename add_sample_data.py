# add_sample_data.py
import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'mahmoodi_shop.settings')
django.setup()

from shop.models import Category, Product

# ایجاد دسته‌بندی‌ها
categories_data = [
    {'name': 'موبایل', 'slug': 'mobile'},
    {'name': 'تبلت', 'slug': 'tablet'},
    {'name': 'لپ‌تاپ', 'slug': 'laptop'},
    {'name': 'هدفون', 'slug': 'headphone'},
    {'name': 'ساعت هوشمند', 'slug': 'smartwatch'},
]

created_categories = []
for cat_data in categories_data:
    category, created = Category.objects.get_or_create(
        name=cat_data['name'],
        defaults={'slug': cat_data['slug']}
    )
    created_categories.append(category)
    print(f"✅ دسته {category.name} ایجاد شد")

# ایجاد محصولات نمونه
products_data = [
    {
        'name': 'سامسونگ گلکسی S24',
        'slug': 'samsung-galaxy-s24',
        'category_name': 'موبایل',
        'description': 'جدیدترین پرچمدار سامسونگ با دوربین 200 مگاپیکسلی',
        'price': 35000000,
        'stock': 10,
        'is_available': True,
        'is_featured': True,
    },
    {
        'name': 'آیفون 15 پرو مکس',
        'slug': 'iphone-15-pro-max',
        'category_name': 'موبایل',
        'description': 'قدرتمندترین آیفون با تراشه A17 Pro',
        'price': 45000000,
        'stock': 5,
        'is_available': True,
        'is_featured': True,
    },
    {
        'name': 'هدفون بیس QC45',
        'slug': 'bose-qc45',
        'category_name': 'هدفون',
        'description': 'هدفون حذف نویز با کیفیت صدای بی‌نظیر',
        'price': 8000000,
        'discount_price': 6500000,
        'stock': 15,
        'is_available': True,
    },
    {
        'name': 'ساعت سامسونگ گلکسی واچ 6',
        'slug': 'samsung-galaxy-watch-6',
        'category_name': 'ساعت هوشمند',
        'description': 'ساعت هوشمند با صفحه نمایش AMOLED',
        'price': 12000000,
        'stock': 8,
        'is_available': True,
        'is_featured': True,
    },
    {
        'name': 'لپ‌تاپ ایسوس ROG',
        'slug': 'asus-rog-laptop',
        'category_name': 'لپ‌تاپ',
        'description': 'لپ‌تاپ گیمینگ با پردازنده اینتل نسل 13',
        'price': 65000000,
        'stock': 3,
        'is_available': True,
    },
    {
        'name': 'تبلت سامسونگ گلکسی تب S9',
        'slug': 'samsung-galaxy-tab-s9',
        'category_name': 'تبلت',
        'description': 'تبلت قدرتمند با صفحه نمایش 11 اینچی',
        'price': 25000000,
        'discount_price': 22000000,
        'stock': 7,
        'is_available': True,
    },
]

for product_data in products_data:
    category_name = product_data.pop('category_name')
    try:
        category = Category.objects.get(name=category_name)
        product, created = Product.objects.get_or_create(
            slug=product_data['slug'],
            defaults={
                **product_data,
                'category': category,
            }
        )
        if created:
            print(f"✅ محصول {product.name} ایجاد شد")
        else:
            print(f"⏩ محصول {product.name} قبلاً وجود داشت")
    except Category.DoesNotExist:
        print(f"❌ دسته {category_name} یافت نشد!")

print("\n🎉 همه داده‌ها با موفقیت اضافه شدند!")