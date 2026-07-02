from django.contrib.auth.models import User
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Count, Sum
from django.http import JsonResponse
from django.template.defaultfilters import floatformat
from django.views.decorators.http import require_POST
from django.utils import timezone
from datetime import timedelta
from django.http import JsonResponse
from .models import Wishlist
import uuid
import random
import string
from .utils import send_order_confirmation, create_notification
import random

from .models import Product, Category, Cart, CartItem, Order, OrderItem, Profile, Review, Coupon
from .forms import RegisterForm, LoginForm, CheckoutForm, ProfileForm, ReviewForm


def index(request):
    """صفحه اصلی"""
    featured_products = Product.objects.filter(is_featured=True, is_available=True)[:8]
    latest_products = Product.objects.filter(is_available=True).order_by('-created')[:8]
    categories = Category.objects.all()

    context = {
        'featured_products': featured_products,
        'latest_products': latest_products,
        'categories': categories,
    }
    return render(request, 'shop/index.html', context)


def product_list(request, category_slug=None):
    """لیست محصولات با جستجوی پیشرفته"""
    products = Product.objects.filter(is_available=True)
    category = None
    categories = Category.objects.all()

    if category_slug:
        category = get_object_or_404(Category, slug=category_slug)
        products = products.filter(category=category)

    # جستجوی پیشرفته
    search_query = request.GET.get('search', '')
    if search_query:
        products = products.filter(
            Q(name__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(category__name__icontains=search_query)  # جستجو در دسته‌بندی
        )

    # فیلتر قیمت
    min_price = request.GET.get('min_price')
    max_price = request.GET.get('max_price')
    if min_price:
        products = products.filter(price__gte=min_price)
    if max_price:
        products = products.filter(price__lte=max_price)

    # مرتب‌سازی
    sort = request.GET.get('sort', '-created')
    sort_options = {
        'price': 'price',
        '-price': '-price',
        'name': 'name',
        '-name': '-name',
        'created': 'created',
        '-created': '-created',
    }
    products = products.order_by(sort_options.get(sort, '-created'))

    context = {
        'products': products,
        'category': category,
        'categories': categories,
        'search_query': search_query,
        'sort': sort,
        'min_price': min_price,
        'max_price': max_price,
    }
    return render(request, 'shop/product_list.html', context)

def about(request):
    """صفحه درباره ما"""
    return render(request, 'shop/about.html')

def generate_tracking_code():
    """تولید کد رهگیری ۱۲ رقمی"""
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=12))

def contact(request):
    """صفحه تماس با ما"""
    return render(request, 'shop/contact.html')
def product_detail(request, slug):
    """جزئیات محصول"""
    product = get_object_or_404(Product, slug=slug, is_available=True)

    # افزایش بازدید (← جدید)
    product.views += 1
    product.save()

    # محصولات مرتبط (← جدید)
    related_products = Product.objects.filter(
        category=product.category,
        is_available=True
    ).exclude(id=product.id)[:4]

    context = {
        'product': product,
        'related_products': related_products,
    }
    return render(request, 'shop/product_detail.html', context)


def get_or_create_cart(request):
    """دریافت یا ساخت سبد خرید"""
    if request.user.is_authenticated:
        cart, created = Cart.objects.get_or_create(user=request.user)
    else:
        session_key = request.session.session_key
        if not session_key:
            request.session.create()
            session_key = request.session.session_key
        cart, created = Cart.objects.get_or_create(session_key=session_key)
    return cart


def cart_view(request):
    """مشاهده سبد خرید"""
    cart = get_or_create_cart(request)

    # دریافت تخفیف از session (← جدید)
    discount = request.session.get('discount', 0)
    final_price = cart.total_price - discount

    context = {
        'cart': cart,
        'discount': discount,
        'final_price': final_price,
    }
    return render(request, 'shop/cart.html', context)


@require_POST
def add_to_cart(request, product_id):
    """افزودن به سبد خرید"""
    product = get_object_or_404(Product, id=product_id, is_available=True)
    quantity = int(request.POST.get('quantity', 1))

    cart = get_or_create_cart(request)
    cart_item, created = CartItem.objects.get_or_create(cart=cart, product=product)

    if not created:
        cart_item.quantity += quantity
    else:
        cart_item.quantity = quantity

    cart_item.save()

    messages.success(request, f'{product.name} به سبد خرید اضافه شد.')

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'message': f'{product.name} به سبد خرید اضافه شد.',
            'cart_count': cart.total_items,
        })

    return redirect('shop:cart')


def get_recommendations(cart_items, limit=4):
    """دریافت محصولات پیشنهادی بر اساس سبد خرید"""
    if not cart_items:
        return Product.objects.filter(is_available=True, is_featured=True)[:limit]

    # دریافت دسته‌بندی‌های محصولات موجود در سبد
    category_ids = cart_items.values_list('product__category_id', flat=True).distinct()

    # محصولات مشابه از همان دسته‌ها
    recommendations = Product.objects.filter(
        is_available=True,
        category_id__in=category_ids
    ).exclude(
        id__in=cart_items.values_list('product_id', flat=True)
    ).order_by('-is_featured', '-created')[:limit]

    # اگر به اندازه کافی محصول وجود نداشت، محصولات ویژه رو اضافه کن
    if recommendations.count() < limit:
        extra = Product.objects.filter(
            is_available=True,
            is_featured=True
        ).exclude(
            id__in=recommendations.values_list('id', flat=True)
        )[:limit - recommendations.count()]
        recommendations = list(recommendations) + list(extra)

    return recommendations[:limit]


def cart_view(request):
    cart = get_or_create_cart(request)

    # دریافت محصولات پیشنهادی
    recommendations = get_recommendations(cart.items.all())

    discount = request.session.get('discount', 0)
    final_price = cart.total_price - discount

    context = {
        'cart': cart,
        'discount': discount,
        'final_price': final_price,
        'recommendations': recommendations,  # ← اضافه شد
    }
    return render(request, 'shop/cart.html', context)

@require_POST
def remove_from_cart(request, item_id):
    """حذف از سبد خرید"""
    cart = get_or_create_cart(request)
    cart_item = get_object_or_404(CartItem, id=item_id, cart=cart)
    cart_item.delete()
    messages.success(request, 'آیتم از سبد خرید حذف شد.')
    return redirect('shop:cart')


@require_POST
def update_cart_quantity(request, item_id):
    """به‌روزرسانی تعداد آیتم سبد خرید"""
    cart = get_or_create_cart(request)
    cart_item = get_object_or_404(CartItem, id=item_id, cart=cart)

    action = request.POST.get('action')
    if action == 'increase':
        cart_item.quantity += 1
    elif action == 'decrease' and cart_item.quantity > 1:
        cart_item.quantity -= 1

    cart_item.save()

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'quantity': cart_item.quantity,
            'item_total': cart_item.total_price,
            'cart_total': cart.total_price,
            'cart_count': cart.total_items,
        })

    return redirect('shop:cart')


def apply_coupon(request):  # ← ویو جدید
    """اعمال کد تخفیف"""
    if request.method == 'POST':
        code = request.POST.get('code')
        try:
            coupon = Coupon.objects.get(code=code)
            if coupon.is_valid():
                cart = get_or_create_cart(request)
                discount = int(cart.total_price * coupon.discount_percent / 100)
                if coupon.max_discount_amount:
                    discount = min(discount, coupon.max_discount_amount)

                request.session['coupon_id'] = coupon.id
                request.session['discount'] = discount

                messages.success(request, f'✅ کد تخفیف {coupon.discount_percent}% اعمال شد!')
            else:
                messages.error(request, '❌ کد تخفیف نامعتبر است یا منقضی شده.')
        except Coupon.DoesNotExist:
            messages.error(request, '❌ کد تخفیف یافت نشد.')

    return redirect('shop:cart')


def checkout(request):
    """تسویه حساب"""
    cart = get_or_create_cart(request)

    if cart.total_items == 0:
        messages.warning(request, 'سبد خرید شما خالی است.')
        return redirect('shop:cart')

    discount = request.session.get('discount', 0)
    final_price = cart.total_price - discount

    if request.method == 'POST':
        form = CheckoutForm(request.POST)
        if form.is_valid():
            order = form.save(commit=False)

            order_number = f"{timezone.now().strftime('%Y%m%d')}{random.randint(1000, 9999)}"
            order.order_number = order_number

            if request.user.is_authenticated:
                order.user = request.user
                profile = request.user.profile
                if not form.cleaned_data.get('phone') and profile.phone:
                    order.phone = profile.phone
                if not form.cleaned_data.get('address') and profile.address:
                    order.address = profile.address
            else:
                order.user = None

            order.total_price = final_price
            order.save()

            # تولید کد رهگیری
            order.tracking_code = generate_tracking_code()
            order.save()

            for item in cart.items.all():
                OrderItem.objects.create(
                    order=order,
                    product=item.product,
                    quantity=item.quantity,
                    price=item.product.final_price
                )
                item.product.stock -= item.quantity
                item.product.save()

            if 'discount' in request.session:
                del request.session['discount']
            if 'coupon_id' in request.session:
                del request.session['coupon_id']

            cart.delete()

            # ارسال ایمیل تایید سفارش
            if order.user and order.user.email:
                try:
                    send_order_confirmation(order)
                except:
                    pass

                # ایجاد اعلان (بدون ایمیل چون قبلاً فرستاده شد)
                try:
                    create_notification(
                        user=order.user,
                        notification_type='order_created',
                        title=f'✅ سفارش #{order.order_number} ثبت شد',
                        message=f'سفارش شما با موفقیت ثبت شد. مبلغ: {int(order.total_price):,} تومان',  # ← اصلاح شد
                        link=f'/order/{order.order_number}/',
                        send_email=False
                    )
                except:
                    pass

            messages.success(request, f'✅ سفارش شما با شماره {order_number} ثبت شد.')
            return redirect('shop:order_detail', order_number=order_number)
    else:
        form = CheckoutForm()
        if request.user.is_authenticated:
            profile = request.user.profile
            initial_data = {
                'first_name': request.user.first_name,
                'last_name': request.user.last_name,
                'email': request.user.email,
                'phone': profile.phone,
                'address': profile.address,
            }
            form = CheckoutForm(initial=initial_data)

    context = {
        'form': form,
        'cart': cart,
        'discount': discount,
        'final_price': final_price,
    }
    return render(request, 'shop/checkout.html', context)

@login_required
def wishlist_view(request):
    """مشاهده لیست علاقه‌مندی‌ها"""
    wishlist_items = Wishlist.objects.filter(user=request.user).order_by('-created')
    return render(request, 'shop/wishlist.html', {'wishlist_items': wishlist_items})


@login_required
def add_to_wishlist(request, product_id):
    """افزودن به علاقه‌مندی‌ها"""
    product = get_object_or_404(Product, id=product_id, is_available=True)

    wishlist_item, created = Wishlist.objects.get_or_create(
        user=request.user,
        product=product
    )

    if created:
        messages.success(request, f'✅ {product.name} به علاقه‌مندی‌ها اضافه شد.')
    else:
        messages.info(request, f'ℹ️ {product.name} قبلاً در علاقه‌مندی‌ها وجود دارد.')

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'created': created,
            'message': f'{product.name} به علاقه‌مندی‌ها اضافه شد.' if created else 'قبلاً اضافه شده است.'
        })

    return redirect(request.META.get('HTTP_REFERER', 'shop:index'))


@login_required
def remove_from_wishlist(request, product_id):
    """حذف از علاقه‌مندی‌ها"""
    Wishlist.objects.filter(user=request.user, product_id=product_id).delete()
    messages.success(request, '✅ محصول از علاقه‌مندی‌ها حذف شد.')
    return redirect('shop:wishlist')
def track_order(request):
    """صفحه پیگیری سفارش با کد رهگیری"""
    tracking_code = request.GET.get('code')
    order = None
    error = None

    if tracking_code:
        try:
            order = Order.objects.get(tracking_code=tracking_code)
        except Order.DoesNotExist:
            error = '❌ کد رهگیری نامعتبر است.'

    context = {
        'order': order,
        'error': error,
        'tracking_code': tracking_code,
    }
    return render(request, 'shop/track_order.html', context)

def order_detail(request, order_number):
    """جزئیات سفارش"""
    order = get_object_or_404(Order, order_number=order_number)

    if request.user.is_authenticated and order.user != request.user:
        messages.warning(request, 'شما به این سفارش دسترسی ندارید.')
        return redirect('shop:index')

    context = {'order': order}
    return render(request, 'shop/order_detail.html', context)


@login_required
def order_list(request):
    """لیست سفارشات کاربر"""
    orders = Order.objects.filter(user=request.user).order_by('-created')
    context = {'orders': orders}
    return render(request, 'shop/order_list.html', context)


def add_review(request, product_id):  # ← ویو جدید
    """افزودن نظر برای محصول"""
    if not request.user.is_authenticated:
        messages.warning(request, 'برای ثبت نظر باید وارد شوید.')
        return redirect('shop:login')

    product = get_object_or_404(Product, id=product_id)

    existing_review = Review.objects.filter(product=product, user=request.user).first()
    if existing_review:
        messages.warning(request, 'شما قبلاً برای این محصول نظر داده‌اید.')
        return redirect('shop:product_detail', slug=product.slug)

    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.product = product
            review.user = request.user
            review.save()
            messages.success(request, '✅ نظر شما با موفقیت ثبت شد و پس از تایید نمایش داده می‌شود.')
            return redirect('shop:product_detail', slug=product.slug)
    else:
        form = ReviewForm()

    context = {'form': form, 'product': product}
    return render(request, 'shop/add_review.html', context)


@login_required
def admin_dashboard(request):  # ← ویو جدید
    """داشبورد مدیریت"""
    if not request.user.is_staff:
        messages.warning(request, 'شما به این صفحه دسترسی ندارید.')
        return redirect('shop:index')

    total_products = Product.objects.count()
    total_orders = Order.objects.count()
    total_users = User.objects.count()
    total_revenue = Order.objects.filter(status='paid').aggregate(Sum('total_price'))['total_price__sum'] or 0

    today = timezone.now().date()
    today_orders = Order.objects.filter(created__date=today)
    pending_orders = Order.objects.filter(status='pending').count()

    top_products = OrderItem.objects.values('product__name').annotate(
        total_sold=Sum('quantity')
    ).order_by('-total_sold')[:5]

    context = {
        'total_products': total_products,
        'total_orders': total_orders,
        'total_users': total_users,
        'total_revenue': total_revenue,
        'today_orders': today_orders,
        'pending_orders': pending_orders,
        'top_products': top_products,
    }
    return render(request, 'shop/admin_dashboard.html', context)


def register(request):
    """ثبت نام کاربر"""
    if request.user.is_authenticated:
        return redirect('shop:index')

    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            Profile.objects.create(user=user)
            login(request, user)
            messages.success(request, f'خوش آمدید {user.username}!')
            return redirect('shop:index')
    else:
        form = RegisterForm()

    context = {'form': form}
    return render(request, 'shop/register.html', context)


def user_login(request):
    """ورود کاربر"""
    if request.user.is_authenticated:
        return redirect('shop:index')

    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                messages.success(request, f'خوش آمدید {user.username}!')

                session_key = request.session.session_key
                if session_key:
                    guest_cart = Cart.objects.filter(session_key=session_key).first()
                    if guest_cart:
                        user_cart, _ = Cart.objects.get_or_create(user=user)
                        for item in guest_cart.items.all():
                            user_item, created = CartItem.objects.get_or_create(
                                cart=user_cart,
                                product=item.product,
                                defaults={'quantity': item.quantity}
                            )
                            if not created:
                                user_item.quantity += item.quantity
                                user_item.save()
                        guest_cart.delete()

                return redirect(request.GET.get('next', 'shop:index'))
    else:
        form = LoginForm()

    context = {'form': form}
    return render(request, 'shop/login.html', context)


def user_logout(request):
    """خروج کاربر"""
    logout(request)
    messages.info(request, 'شما خارج شدید.')
    return redirect('shop:index')


@login_required
def profile(request):
    """پروفایل کاربر"""
    profile = request.user.profile

    if request.method == 'POST':
        form = ProfileForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, 'پروفایل شما به‌روزرسانی شد.')
            return redirect('shop:profile')
    else:
        form = ProfileForm(instance=profile)

    context = {'form': form, 'profile': profile}
    return render(request, 'shop/profile.html', context)


def handler404(request, exception):
    return render(request, 'shop/404.html', status=404)


def handler500(request):
    return render(request, 'shop/500.html', status=500)