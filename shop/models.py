from django.db import models
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone


class Category(models.Model):
    """دسته‌بندی محصولات"""
    name = models.CharField(max_length=100, verbose_name="نام دسته")
    slug = models.SlugField(unique=True, verbose_name="اسلاگ")
    image = models.ImageField(upload_to='categories/', blank=True, null=True, verbose_name="تصویر")

    class Meta:
        verbose_name = "دسته‌بندی"
        verbose_name_plural = "دسته‌بندی‌ها"

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('shop:product_list_by_category', args=[self.slug])


class Product(models.Model):
    """مدل محصول"""
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products', verbose_name="دسته")
    name = models.CharField(max_length=200, verbose_name="نام محصول")
    slug = models.SlugField(unique=True, verbose_name="اسلاگ")
    description = models.TextField(verbose_name="توضیحات")
    price = models.DecimalField(max_digits=10, decimal_places=0, verbose_name="قیمت (تومان)")
    discount_price = models.DecimalField(max_digits=10, decimal_places=0, null=True, blank=True,
                                         verbose_name="قیمت تخفیف")
    stock = models.PositiveIntegerField(default=0, verbose_name="موجودی")
    image = models.ImageField(upload_to='products/', blank=True, null=True, verbose_name="تصویر اصلی")
    image2 = models.ImageField(upload_to='products/', blank=True, null=True, verbose_name="تصویر دوم")
    image3 = models.ImageField(upload_to='products/', blank=True, null=True, verbose_name="تصویر سوم")
    is_available = models.BooleanField(default=True, verbose_name="موجود")
    is_featured = models.BooleanField(default=False, verbose_name="محصول ویژه")
    views = models.PositiveIntegerField(default=0, verbose_name="تعداد بازدید")  # ← جدید
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "محصول"
        verbose_name_plural = "محصولات"
        ordering = ['-created']

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('shop:product_detail', args=[self.slug])

    @property
    def final_price(self):
        """قیمت نهایی با احتساب تخفیف"""
        return self.discount_price if self.discount_price else self.price

    @property
    def discount_percent(self):
        """درصد تخفیف"""
        if self.discount_price:
            return int((self.price - self.discount_price) / self.price * 100)
        return 0

    @property
    def average_rating(self):  # ← جدید
        """میانگین امتیازات"""
        reviews = self.reviews.filter(is_approved=True)
        if reviews:
            return sum(r.rating for r in reviews) / len(reviews)
        return 0

    @property
    def reviews_count(self):  # ← جدید
        """تعداد نظرات"""
        return self.reviews.filter(is_approved=True).count()


class Review(models.Model):  # ← مدل جدید
    """نظر و امتیاز برای محصول"""
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reviews', verbose_name="محصول")
    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="کاربر")
    rating = models.PositiveSmallIntegerField(choices=[(i, i) for i in range(1, 6)], verbose_name="امتیاز")
    comment = models.TextField(verbose_name="نظر")
    is_approved = models.BooleanField(default=False, verbose_name="تایید شده")
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "نظر"
        verbose_name_plural = "نظرات"
        ordering = ['-created']
        unique_together = ['product', 'user']

    def __str__(self):
        return f"{self.user.username} - {self.product.name} - {self.rating}⭐"


class Coupon(models.Model):  # ← مدل جدید
    """کد تخفیف"""
    code = models.CharField(max_length=50, unique=True, verbose_name="کد")
    discount_percent = models.PositiveIntegerField(default=0, verbose_name="درصد تخفیف")
    max_discount_amount = models.DecimalField(max_digits=10, decimal_places=0, null=True, blank=True,
                                              verbose_name="حداکثر مبلغ تخفیف")
    valid_from = models.DateTimeField(verbose_name="از تاریخ")
    valid_to = models.DateTimeField(verbose_name="تا تاریخ")
    usage_limit = models.PositiveIntegerField(default=1, verbose_name="تعداد استفاده مجاز")
    used_count = models.PositiveIntegerField(default=0, verbose_name="تعداد استفاده شده")
    is_active = models.BooleanField(default=True, verbose_name="فعال")

    class Meta:
        verbose_name = "کد تخفیف"
        verbose_name_plural = "کدهای تخفیف"

    def __str__(self):
        return self.code

    def is_valid(self):
        """بررسی معتبر بودن کد"""
        now = timezone.now()
        return (self.is_active and
                self.valid_from <= now <= self.valid_to and
                self.used_count < self.usage_limit)


class Cart(models.Model):
    """سبد خرید"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, verbose_name="کاربر")
    session_key = models.CharField(max_length=40, null=True, blank=True, verbose_name="کلید جلسه")
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "سبد خرید"
        verbose_name_plural = "سبدهای خرید"

    def __str__(self):
        return f"سبد خرید {self.id}"

    @property
    def total_price(self):
        return sum(item.total_price for item in self.items.all())

    @property
    def total_items(self):
        return sum(item.quantity for item in self.items.all())


class CartItem(models.Model):
    """آیتم سبد خرید"""
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items', verbose_name="سبد خرید")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, verbose_name="محصول")
    quantity = models.PositiveIntegerField(default=1, verbose_name="تعداد")

    class Meta:
        verbose_name = "آیتم سبد خرید"
        verbose_name_plural = "آیتم‌های سبد خرید"

    def __str__(self):
        return f"{self.product.name} x {self.quantity}"

    @property
    def total_price(self):
        return self.quantity * self.product.final_price


class Order(models.Model):
    """سفارش"""
    STATUS_CHOICES = (
        ('pending', '⏳ در انتظار پرداخت'),
        ('processing', '🔄 در حال پردازش'),  # ← جدید
        ('shipped', '🚚 ارسال شده'),
        ('delivered', '✅ تحویل داده شده'),
        ('cancelled', '❌ لغو شده'),
    )
    tracking_code = models.CharField(max_length=20, blank=True, null=True, verbose_name="کد رهگیری")
    is_tracking_available = models.BooleanField(default=False, verbose_name="قابل پیگیری")
    estimated_delivery = models.DateTimeField(null=True, blank=True, verbose_name="تخمین زمان تحویل")

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders', verbose_name="کاربر")
    order_number = models.CharField(max_length=20, unique=True, verbose_name="شماره سفارش")
    first_name = models.CharField(max_length=50, verbose_name="نام")
    last_name = models.CharField(max_length=50, verbose_name="نام خانوادگی")
    email = models.EmailField(verbose_name="ایمیل")
    phone = models.CharField(max_length=15, verbose_name="شماره تلفن")
    address = models.TextField(verbose_name="آدرس")
    city = models.CharField(max_length=100, verbose_name="شهر")
    postal_code = models.CharField(max_length=20, verbose_name="کد پستی")

    total_price = models.DecimalField(max_digits=10, decimal_places=0, verbose_name="قیمت کل")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name="وضعیت")
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "سفارش"
        verbose_name_plural = "سفارشات"
        ordering = ['-created']

    def __str__(self):
        return f"سفارش #{self.order_number} - {self.user.username}"


class Wishlist(models.Model):
    """لیست علاقه‌مندی‌ها"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='wishlist', verbose_name="کاربر")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='wishlisted_by', verbose_name="محصول")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "علاقه‌مندی"
        verbose_name_plural = "علاقه‌مندی‌ها"
        unique_together = ['user', 'product']  # هر کاربر فقط یک بار می‌تونه محصول رو به علاقه‌مندی اضافه کنه

    def __str__(self):
        return f"{self.user.username} - {self.product.name}"

class OrderItem(models.Model):
    """آیتم سفارش"""
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items', verbose_name="سفارش")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, verbose_name="محصول")
    quantity = models.PositiveIntegerField(verbose_name="تعداد")
    price = models.DecimalField(max_digits=10, decimal_places=0, verbose_name="قیمت")

    class Meta:
        verbose_name = "آیتم سفارش"
        verbose_name_plural = "آیتم‌های سفارش"

    def __str__(self):
        return f"{self.product.name} x {self.quantity}"

    @property
    def total_price(self):
        return self.quantity * self.price


class Notification(models.Model):
    """مدل اعلان‌ها"""
    NOTIFICATION_TYPES = (
        ('order_created', 'سفارش جدید'),
        ('order_status', 'تغییر وضعیت سفارش'),
        ('low_stock', 'موجودی کم'),
        ('new_review', 'نظر جدید'),
        ('welcome', 'خوش‌آمدگویی'),
        ('promotion', 'تخفیف و پیشنهاد'),
    )

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications', verbose_name="کاربر")
    type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES, verbose_name="نوع")
    title = models.CharField(max_length=200, verbose_name="عنوان")
    message = models.TextField(verbose_name="پیام")
    link = models.CharField(max_length=200, blank=True, null=True, verbose_name="لینک")
    is_read = models.BooleanField(default=False, verbose_name="خوانده شده")
    is_sent = models.BooleanField(default=False, verbose_name="ارسال شده")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "اعلان"
        verbose_name_plural = "اعلان‌ها"
        ordering = ['-created']

    def __str__(self):
        return f"{self.user.username} - {self.title}"


class Wishlist(models.Model):
    """لیست علاقه‌مندی‌ها"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='wishlist', verbose_name="کاربر")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='wishlisted_by', verbose_name="محصول")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "علاقه‌مندی"
        verbose_name_plural = "علاقه‌مندی‌ها"
        unique_together = ['user', 'product']

    def __str__(self):
        return f"{self.user.username} - {self.product.name}"

class Profile(models.Model):
    """پروفایل کاربر"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile', verbose_name="کاربر")
    phone = models.CharField(max_length=15, blank=True, verbose_name="شماره تلفن")
    address = models.TextField(blank=True, verbose_name="آدرس")
    avatar = models.ImageField(upload_to='avatars/', default='avatars/default.png', verbose_name="تصویر پروفایل")

    class Meta:
        verbose_name = "پروفایل"
        verbose_name_plural = "پروفایل‌ها"

    def __str__(self):
        return f"پروفایل {self.user.username}"