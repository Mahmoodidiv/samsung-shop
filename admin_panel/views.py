from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Count, Sum, Q
from django.utils import timezone
from django.http import JsonResponse
from django.core.paginator import Paginator
import random
from django.db.models import Count, Sum, Q
from django.utils import timezone
from datetime import timedelta
import json
import string
from datetime import datetime, timedelta

from shop.models import (
    Product, Category, Order, OrderItem,
    User, Profile, Review, Coupon, Cart, CartItem
)


# ============================================
# دکوریتور بررسی ادمین
# ============================================
def admin_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.warning(request, 'لطفا ابتدا وارد شوید.')
            return redirect('shop:login')
        if not request.user.is_staff:
            messages.warning(request, 'شما به این صفحه دسترسی ندارید.')
            return redirect('shop:index')
        return view_func(request, *args, **kwargs)

    return wrapper


# ============================================
# 1. داشبورد اصلی
# ============================================
@admin_required
def dashboard(request):
    """داشبورد اصلی مدیریت با آمار کامل"""
    today = timezone.now().date()
    last_week = today - timedelta(days=7)

    # آمار کلی
    context = {
        'total_products': Product.objects.count(),
        'total_orders': Order.objects.count(),
        'total_users': User.objects.count(),
        'total_categories': Category.objects.count(),
        'total_reviews': Review.objects.count(),
        'total_coupons': Coupon.objects.count(),
        'total_revenue': Order.objects.filter(status='paid').aggregate(Sum('total_price'))['total_price__sum'] or 0,

        # سفارشات
        'pending_orders': Order.objects.filter(status='pending').count(),
        'processing_orders': Order.objects.filter(status='processing').count(),
        'shipped_orders': Order.objects.filter(status='shipped').count(),
        'delivered_orders': Order.objects.filter(status='delivered').count(),
        'cancelled_orders': Order.objects.filter(status='cancelled').count(),

        # نظرات
        'pending_reviews': Review.objects.filter(is_approved=False).count(),
        'approved_reviews': Review.objects.filter(is_approved=True).count(),

        # امروز
        'today_orders': Order.objects.filter(created__date=today).count(),
        'today_revenue': Order.objects.filter(created__date=today, status='paid').aggregate(Sum('total_price'))[
                             'total_price__sum'] or 0,

        # هفته گذشته
        'week_orders': Order.objects.filter(created__date__gte=last_week).count(),
        'week_revenue': Order.objects.filter(created__date__gte=last_week, status='paid').aggregate(Sum('total_price'))[
                            'total_price__sum'] or 0,

        # موجودی
        'low_stock_products': Product.objects.filter(stock__lte=5, is_available=True).count(),
        'out_of_stock': Product.objects.filter(stock=0, is_available=True).count(),

        # پرفروش‌ترین
        'top_products': OrderItem.objects.values('product__name', 'product__id').annotate(
            total_sold=Sum('quantity')
        ).order_by('-total_sold')[:10],

        # آخرین سفارشات
        'recent_orders': Order.objects.all().order_by('-created')[:10],

        # آخرین کاربران
        'recent_users': User.objects.all().order_by('-date_joined')[:5],
    }
    return render(request, 'admin_panel/dashboard.html', context)


@admin_required
def reports_advanced(request):
    """گزارشات پیشرفته با Chart.js"""

    # داده‌های ۱۲ ماه اخیر
    months = []
    monthly_orders = []
    monthly_revenue = []

    today = timezone.now()
    for i in range(11, -1, -1):
        month = today - timedelta(days=30 * i)
        month_start = month.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        month_end = (month_start + timedelta(days=31)).replace(day=1) - timedelta(seconds=1)

        month_orders = Order.objects.filter(created__range=[month_start, month_end])
        months.append(month.strftime('%B %Y'))
        monthly_orders.append(month_orders.count())
        monthly_revenue.append(
            float(month_orders.filter(status='paid').aggregate(Sum('total_price'))['total_price__sum'] or 0))

    # داده‌های روزانه ۳۰ روز اخیر
    daily_data = []
    for i in range(29, -1, -1):
        day = today - timedelta(days=i)
        day_start = day.replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day.replace(hour=23, minute=59, second=59, microsecond=999999)

        day_orders = Order.objects.filter(created__range=[day_start, day_end])
        daily_data.append({
            'date': day.strftime('%Y-%m-%d'),
            'orders': day_orders.count(),
            'revenue': float(day_orders.filter(status='paid').aggregate(Sum('total_price'))['total_price__sum'] or 0)
        })

    # پرفروش‌ترین محصولات
    top_products = list(OrderItem.objects.values('product__name').annotate(
        total_sold=Sum('quantity')
    ).order_by('-total_sold')[:10])

    # فروش به تفکیک دسته
    category_sales = list(Category.objects.annotate(
        total_sold=Sum('products__orderitem__quantity')
    ).order_by('-total_sold')[:8])

    # وضعیت سفارشات
    status_data = []
    for key, value in Order.STATUS_CHOICES:
        count = Order.objects.filter(status=key).count()
        if count > 0:
            status_data.append({'status': value, 'count': count})

    context = {
        'months': json.dumps(months),
        'monthly_orders': json.dumps(monthly_orders),
        'monthly_revenue': json.dumps(monthly_revenue),
        'daily_data': json.dumps(daily_data),
        'top_products': json.dumps(top_products),
        'category_sales': json.dumps(category_sales),
        'status_data': json.dumps(status_data),
    }
    return render(request, 'admin_panel/reports_advanced.html', context)
# ============================================
# 2. مدیریت محصولات (کامل)
# ============================================
@admin_required
def products_manage(request):
    """مدیریت محصولات با جستجو و فیلتر"""
    products = Product.objects.all().order_by('-created')
    categories = Category.objects.all()

    # جستجو
    search = request.GET.get('search', '')
    if search:
        products = products.filter(
            Q(name__icontains=search) |
            Q(description__icontains=search)
        )

    # فیلتر بر اساس دسته
    category_id = request.GET.get('category')
    if category_id:
        products = products.filter(category_id=category_id)

    # فیلتر بر اساس وضعیت
    status = request.GET.get('status')
    if status == 'available':
        products = products.filter(is_available=True)
    elif status == 'unavailable':
        products = products.filter(is_available=False)
    elif status == 'featured':
        products = products.filter(is_featured=True)
    elif status == 'low_stock':
        products = products.filter(stock__lte=5, is_available=True)

    # مرتب‌سازی
    sort = request.GET.get('sort', '-created')
    products = products.order_by(sort)

    # صفحه‌بندی
    paginator = Paginator(products, 20)
    page_number = request.GET.get('page')
    products_page = paginator.get_page(page_number)

    return render(request, 'admin_panel/products.html', {
        'products': products_page,
        'categories': categories,
        'search': search,
        'selected_category': category_id,
        'selected_status': status,
        'sort': sort,
        'total_products': products.count(),
    })


@admin_required
def product_add(request):
    """افزودن محصول جدید"""
    categories = Category.objects.all()

    if request.method == 'POST':
        try:
            category = Category.objects.get(id=request.POST.get('category'))

            # تولید slug اگر وارد نشده
            slug = request.POST.get('slug')
            if not slug:
                slug = request.POST.get('name').replace(' ', '-').lower()

            product = Product.objects.create(
                category=category,
                name=request.POST.get('name'),
                slug=slug,
                description=request.POST.get('description'),
                price=request.POST.get('price'),
                discount_price=request.POST.get('discount_price') or None,
                stock=request.POST.get('stock'),
                is_available=request.POST.get('is_available') == 'on',
                is_featured=request.POST.get('is_featured') == 'on',
            )

            # پردازش تصاویر
            if request.FILES.get('image'):
                product.image = request.FILES.get('image')
            if request.FILES.get('image2'):
                product.image2 = request.FILES.get('image2')
            if request.FILES.get('image3'):
                product.image3 = request.FILES.get('image3')
            product.save()

            messages.success(request, f'✅ محصول {product.name} با موفقیت اضافه شد.')
            return redirect('admin_panel:products')
        except Exception as e:
            messages.error(request, f'❌ خطا: {str(e)}')

    return render(request, 'admin_panel/product_add.html', {'categories': categories})


@admin_required
def product_edit(request, product_id):
    """ویرایش محصول"""
    product = get_object_or_404(Product, id=product_id)
    categories = Category.objects.all()

    if request.method == 'POST':
        try:
            category = Category.objects.get(id=request.POST.get('category'))

            slug = request.POST.get('slug')
            if not slug:
                slug = request.POST.get('name').replace(' ', '-').lower()

            product.category = category
            product.name = request.POST.get('name')
            product.slug = slug
            product.description = request.POST.get('description')
            product.price = request.POST.get('price')
            product.discount_price = request.POST.get('discount_price') or None
            product.stock = request.POST.get('stock')
            product.is_available = request.POST.get('is_available') == 'on'
            product.is_featured = request.POST.get('is_featured') == 'on'

            if request.FILES.get('image'):
                product.image = request.FILES.get('image')
            if request.FILES.get('image2'):
                product.image2 = request.FILES.get('image2')
            if request.FILES.get('image3'):
                product.image3 = request.FILES.get('image3')

            product.save()
            messages.success(request, f'✅ محصول {product.name} با موفقیت ویرایش شد.')
            return redirect('admin_panel:products')
        except Exception as e:
            messages.error(request, f'❌ خطا: {str(e)}')

    return render(request, 'admin_panel/product_edit.html', {
        'product': product,
        'categories': categories,
    })


@admin_required
def product_delete(request, product_id):
    """حذف محصول"""
    product = get_object_or_404(Product, id=product_id)

    if request.method == 'POST':
        product_name = product.name
        product.delete()
        messages.success(request, f'✅ محصول {product_name} با موفقیت حذف شد.')
        return redirect('admin_panel:products')

    return render(request, 'admin_panel/product_delete.html', {'product': product})


@admin_required
def product_toggle_status(request, product_id):
    """تغییر وضعیت موجودی محصول"""
    product = get_object_or_404(Product, id=product_id)
    product.is_available = not product.is_available
    product.save()
    status = "موجود" if product.is_available else "ناموجود"
    messages.success(request, f'✅ وضعیت محصول {product.name} به "{status}" تغییر کرد.')
    return redirect('admin_panel:products')


# ============================================
# 3. مدیریت دسته‌بندی‌ها (کامل)
# ============================================
@admin_required
def categories_manage(request):
    """مدیریت دسته‌بندی‌ها"""
    categories = Category.objects.all().annotate(
        product_count=Count('products')
    ).order_by('name')
    return render(request, 'admin_panel/categories.html', {'categories': categories})


@admin_required
def category_add(request):
    """افزودن دسته‌بندی جدید"""
    if request.method == 'POST':
        try:
            slug = request.POST.get('slug')
            if not slug:
                slug = request.POST.get('name').replace(' ', '-').lower()

            Category.objects.create(
                name=request.POST.get('name'),
                slug=slug,
            )
            messages.success(request, f'✅ دسته‌بندی {request.POST.get("name")} اضافه شد.')
            return redirect('admin_panel:categories')
        except Exception as e:
            messages.error(request, f'❌ خطا: {str(e)}')

    return render(request, 'admin_panel/category_add.html')


@admin_required
def category_edit(request, category_id):
    """ویرایش دسته‌بندی"""
    category = get_object_or_404(Category, id=category_id)

    if request.method == 'POST':
        try:
            slug = request.POST.get('slug')
            if not slug:
                slug = request.POST.get('name').replace(' ', '-').lower()

            category.name = request.POST.get('name')
            category.slug = slug
            category.save()
            messages.success(request, f'✅ دسته‌بندی {category.name} ویرایش شد.')
            return redirect('admin_panel:categories')
        except Exception as e:
            messages.error(request, f'❌ خطا: {str(e)}')

    return render(request, 'admin_panel/category_edit.html', {'category': category})


@admin_required
def category_delete(request, category_id):
    """حذف دسته‌بندی"""
    category = get_object_or_404(Category, id=category_id)

    if request.method == 'POST':
        # بررسی اینکه دسته خالی نیست
        if category.products.count() > 0:
            messages.error(request, f'❌ دسته‌بندی {category.name} خالی نیست! ابتدا محصولات آن را انتقال دهید.')
            return redirect('admin_panel:categories')

        category_name = category.name
        category.delete()
        messages.success(request, f'✅ دسته‌بندی {category_name} حذف شد.')
        return redirect('admin_panel:categories')

    return render(request, 'admin_panel/category_delete.html', {'category': category})


# ============================================
# 4. مدیریت سفارشات (کامل)
# ============================================
@admin_required
def orders_manage(request):
    """مدیریت سفارشات با فیلتر"""
    orders = Order.objects.all().order_by('-created')

    # فیلتر بر اساس وضعیت
    status = request.GET.get('status')
    if status:
        orders = orders.filter(status=status)

    # فیلتر بر اساس تاریخ
    date_filter = request.GET.get('date')
    if date_filter == 'today':
        orders = orders.filter(created__date=timezone.now().date())
    elif date_filter == 'week':
        orders = orders.filter(created__date__gte=timezone.now().date() - timedelta(days=7))
    elif date_filter == 'month':
        orders = orders.filter(created__date__gte=timezone.now().date() - timedelta(days=30))

    # جستجو
    search = request.GET.get('search', '')
    if search:
        orders = orders.filter(
            Q(order_number__icontains=search) |
            Q(user__username__icontains=search) |
            Q(first_name__icontains=search) |
            Q(last_name__icontains=search)
        )

    # صفحه‌بندی
    paginator = Paginator(orders, 20)
    page_number = request.GET.get('page')
    orders_page = paginator.get_page(page_number)

    return render(request, 'admin_panel/orders.html', {
        'orders': orders_page,
        'status': status,
        'date_filter': date_filter,
        'search': search,
        'total_orders': orders.count(),
        'status_choices': Order.STATUS_CHOICES,
    })


@admin_required
def order_detail_admin(request, order_id):
    """جزئیات سفارش در پنل مدیریت"""
    order = get_object_or_404(Order, id=order_id)
    return render(request, 'admin_panel/order_detail.html', {'order': order})


@admin_required
def order_status_change(request, order_id):
    """تغییر وضعیت سفارش"""
    order = get_object_or_404(Order, id=order_id)

    if request.method == 'POST':
        new_status = request.POST.get('status')
        if new_status in dict(Order.STATUS_CHOICES):
            order.status = new_status
            order.save()
            messages.success(request, f'✅ وضعیت سفارش #{order.order_number} به {order.get_status_display()} تغییر کرد.')
        else:
            messages.error(request, '❌ وضعیت نامعتبر است.')

    return redirect('admin_panel:orders')


@admin_required
def order_delete(request, order_id):
    """حذف سفارش"""
    order = get_object_or_404(Order, id=order_id)

    if request.method == 'POST':
        order_number = order.order_number
        order.delete()
        messages.success(request, f'✅ سفارش #{order_number} با موفقیت حذف شد.')
        return redirect('admin_panel:orders')

    return render(request, 'admin_panel/order_delete.html', {'order': order})


# ============================================
# 5. مدیریت کاربران (کامل)
# ============================================
@admin_required
def users_manage(request):
    """مدیریت کاربران با جستجو"""
    users = User.objects.all().order_by('-date_joined')

    search = request.GET.get('search', '')
    if search:
        users = users.filter(
            Q(username__icontains=search) |
            Q(email__icontains=search) |
            Q(first_name__icontains=search) |
            Q(last_name__icontains=search)
        )

    # فیلتر بر اساس نقش
    role = request.GET.get('role')
    if role == 'staff':
        users = users.filter(is_staff=True)
    elif role == 'active':
        users = users.filter(is_active=True)
    elif role == 'inactive':
        users = users.filter(is_active=False)

    # صفحه‌بندی
    paginator = Paginator(users, 20)
    page_number = request.GET.get('page')
    users_page = paginator.get_page(page_number)

    return render(request, 'admin_panel/users.html', {
        'users': users_page,
        'search': search,
        'role': role,
        'total_users': users.count(),
    })


@admin_required
def user_detail_admin(request, user_id):
    """جزئیات کامل کاربر"""
    user = get_object_or_404(User, id=user_id)
    orders = Order.objects.filter(user=user).order_by('-created')
    reviews = Review.objects.filter(user=user).order_by('-created')
    cart = Cart.objects.filter(user=user).first()

    return render(request, 'admin_panel/user_detail.html', {
        'user': user,
        'orders': orders,
        'reviews': reviews,
        'cart': cart,
    })


@admin_required
def user_block(request, user_id):
    """مسدود/فعال کردن کاربر"""
    user = get_object_or_404(User, id=user_id)
    user.is_active = not user.is_active
    user.save()
    status = "مسدود" if not user.is_active else "فعال"
    messages.success(request, f'✅ کاربر {user.username} {status} شد.')
    return redirect('admin_panel:users')


@admin_required
def user_make_staff(request, user_id):
    """ادمین کردن کاربر"""
    user = get_object_or_404(User, id=user_id)
    user.is_staff = not user.is_staff
    user.save()
    status = "ادمین" if user.is_staff else "کاربر عادی"
    messages.success(request, f'✅ کاربر {user.username} به {status} تبدیل شد.')
    return redirect('admin_panel:users')


# ============================================
# 6. مدیریت نظرات (کامل)
# ============================================
@admin_required
def reviews_manage(request):
    """مدیریت نظرات با فیلتر"""
    reviews = Review.objects.all().order_by('-created')

    # فیلتر بر اساس وضعیت
    filter_status = request.GET.get('status')
    if filter_status == 'pending':
        reviews = reviews.filter(is_approved=False)
    elif filter_status == 'approved':
        reviews = reviews.filter(is_approved=True)

    # فیلتر بر اساس امتیاز
    rating = request.GET.get('rating')
    if rating:
        reviews = reviews.filter(rating=rating)

    # جستجو
    search = request.GET.get('search', '')
    if search:
        reviews = reviews.filter(
            Q(product__name__icontains=search) |
            Q(user__username__icontains=search) |
            Q(comment__icontains=search)
        )

    # صفحه‌بندی
    paginator = Paginator(reviews, 20)
    page_number = request.GET.get('page')
    reviews_page = paginator.get_page(page_number)

    return render(request, 'admin_panel/reviews.html', {
        'reviews': reviews_page,
        'pending_count': Review.objects.filter(is_approved=False).count(),
        'approved_count': Review.objects.filter(is_approved=True).count(),
        'filter_status': filter_status,
        'rating': rating,
        'search': search,
        'total_reviews': reviews.count(),
    })


@admin_required
def review_approve(request, review_id):
    """تایید نظر"""
    review = get_object_or_404(Review, id=review_id)
    review.is_approved = True
    review.save()
    messages.success(request, f'✅ نظر {review.user.username} تایید شد.')
    return redirect('admin_panel:reviews')


@admin_required
def review_reject(request, review_id):
    """رد نظر (حذف)"""
    review = get_object_or_404(Review, id=review_id)
    review.delete()
    messages.success(request, '✅ نظر با موفقیت حذف شد.')
    return redirect('admin_panel:reviews')


@admin_required
def review_bulk_approve(request):
    """تایید چند نظر با هم"""
    if request.method == 'POST':
        review_ids = request.POST.get('review_ids', '')
        if review_ids:
            ids = [int(id) for id in review_ids.split(',') if id]
            count = Review.objects.filter(id__in=ids).update(is_approved=True)
            messages.success(request, f'✅ {count} نظر با موفقیت تایید شدند.')
    return redirect('admin_panel:reviews')


# ============================================
# 7. مدیریت کدهای تخفیف (کامل)
# ============================================
@admin_required
def coupons_manage(request):
    """مدیریت کدهای تخفیف"""
    coupons = Coupon.objects.all().order_by('-valid_from')
    return render(request, 'admin_panel/coupons.html', {'coupons': coupons})


@admin_required
def coupon_add(request):
    """افزودن کد تخفیف جدید"""
    if request.method == 'POST':
        try:
            code = request.POST.get('code')
            if not code:
                code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))

            Coupon.objects.create(
                code=code.upper(),
                discount_percent=request.POST.get('discount_percent'),
                max_discount_amount=request.POST.get('max_discount_amount') or None,
                valid_from=request.POST.get('valid_from'),
                valid_to=request.POST.get('valid_to'),
                usage_limit=request.POST.get('usage_limit') or 1,
                is_active=request.POST.get('is_active') == 'on',
            )
            messages.success(request, f'✅ کد تخفیف {code} با موفقیت ایجاد شد.')
            return redirect('admin_panel:coupons')
        except Exception as e:
            messages.error(request, f'❌ خطا: {str(e)}')

    return render(request, 'admin_panel/coupon_add.html')


@admin_required
def coupon_edit(request, coupon_id):
    """ویرایش کد تخفیف"""
    coupon = get_object_or_404(Coupon, id=coupon_id)

    if request.method == 'POST':
        try:
            coupon.discount_percent = request.POST.get('discount_percent')
            coupon.max_discount_amount = request.POST.get('max_discount_amount') or None
            coupon.valid_from = request.POST.get('valid_from')
            coupon.valid_to = request.POST.get('valid_to')
            coupon.usage_limit = request.POST.get('usage_limit') or 1
            coupon.is_active = request.POST.get('is_active') == 'on'
            coupon.save()
            messages.success(request, f'✅ کد تخفیف {coupon.code} ویرایش شد.')
            return redirect('admin_panel:coupons')
        except Exception as e:
            messages.error(request, f'❌ خطا: {str(e)}')

    return render(request, 'admin_panel/coupon_edit.html', {'coupon': coupon})


@admin_required
def coupon_delete(request, coupon_id):
    """حذف کد تخفیف"""
    coupon = get_object_or_404(Coupon, id=coupon_id)

    if request.method == 'POST':
        code = coupon.code
        coupon.delete()
        messages.success(request, f'✅ کد تخفیف {code} حذف شد.')
        return redirect('admin_panel:coupons')

    return render(request, 'admin_panel/coupon_delete.html', {'coupon': coupon})


# ============================================
# 8. موجودی کم
# ============================================
@admin_required
def low_stock_products(request):
    """محصولات با موجودی کم"""
    products = Product.objects.filter(stock__lte=5, is_available=True).order_by('stock')
    return render(request, 'admin_panel/low_stock.html', {'products': products})


# ============================================
# 9. گزارشات فروش
# ============================================
@admin_required
def reports(request):
    """گزارشات فروش"""
    today = timezone.now().date()

    # فروش روزانه 30 روز اخیر
    daily_sales = []
    for i in range(30, -1, -1):
        date = today - timedelta(days=i)
        day_orders = Order.objects.filter(created__date=date)
        daily_sales.append({
            'date': date.strftime('%Y/%m/%d'),
            'count': day_orders.count(),
            'revenue': day_orders.filter(status='paid').aggregate(Sum('total_price'))['total_price__sum'] or 0,
        })

    # فروش به تفکیک دسته
    category_sales = Category.objects.annotate(
        total_sold=Sum('products__orderitem__quantity'),
        total_revenue=Sum('products__orderitem__price')
    ).order_by('-total_revenue')

    return render(request, 'admin_panel/reports.html', {
        'daily_sales': daily_sales,
        'category_sales': category_sales,
    })