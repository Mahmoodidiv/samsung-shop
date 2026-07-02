from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User
from .models import Category, Product, Cart, CartItem, Order, OrderItem, Profile, Review, Coupon


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug']
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ['name']


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'price', 'discount_price', 'stock', 'is_available', 'is_featured', 'views']
    list_filter = ['category', 'is_available', 'is_featured']
    list_editable = ['price', 'discount_price', 'stock', 'is_available', 'is_featured']
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ['name', 'description']


@admin.register(Review)  # ← جدید
class ReviewAdmin(admin.ModelAdmin):
    list_display = ['product', 'user', 'rating', 'is_approved', 'created']
    list_filter = ['rating', 'is_approved']
    list_editable = ['is_approved']
    search_fields = ['product__name', 'user__username']


@admin.register(Coupon)  # ← جدید
class CouponAdmin(admin.ModelAdmin):
    list_display = ['code', 'discount_percent', 'valid_from', 'valid_to', 'is_active']
    list_filter = ['is_active']
    search_fields = ['code']


class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0
    raw_id_fields = ['product']


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'session_key', 'total_items', 'total_price', 'created']
    list_filter = ['created']
    inlines = [CartItemInline]

    def total_items(self, obj):
        return obj.total_items

    total_items.short_description = 'تعداد آیتم‌ها'

    def total_price(self, obj):
        return f"{obj.total_price:,} تومان"

    total_price.short_description = 'قیمت کل'


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    raw_id_fields = ['product']


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['order_number', 'user', 'first_name', 'last_name', 'total_price_display', 'status', 'created']
    list_filter = ['status', 'created']
    search_fields = ['order_number', 'first_name', 'last_name', 'email']
    inlines = [OrderItemInline]

    def total_price_display(self, obj):
        return f"{obj.total_price:,} تومان"

    total_price_display.short_description = 'قیمت کل'


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ['order', 'product', 'quantity', 'price']
    raw_id_fields = ['order', 'product']


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'phone', 'address']
    search_fields = ['user__username', 'phone']


class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False
    verbose_name_plural = 'پروفایل'


class CustomUserAdmin(UserAdmin):
    inlines = [ProfileInline]
    list_display = ['username', 'email', 'first_name', 'last_name', 'is_staff']


admin.site.unregister(User)
admin.site.register(User, CustomUserAdmin)