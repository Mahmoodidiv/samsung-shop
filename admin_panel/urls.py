from django.urls import path
from . import views

app_name = 'admin_panel'

urlpatterns = [
    # 1. داشبورد
    path('', views.dashboard, name='dashboard'),

    # 2. مدیریت محصولات
    path('products/', views.products_manage, name='products'),
    path('products/add/', views.product_add, name='product_add'),
    path('products/edit/<int:product_id>/', views.product_edit, name='product_edit'),
    path('products/delete/<int:product_id>/', views.product_delete, name='product_delete'),
    path('products/toggle/<int:product_id>/', views.product_toggle_status, name='product_toggle'),

    # 3. مدیریت دسته‌بندی‌ها
    path('categories/', views.categories_manage, name='categories'),
    path('categories/add/', views.category_add, name='category_add'),
    path('categories/edit/<int:category_id>/', views.category_edit, name='category_edit'),
    path('categories/delete/<int:category_id>/', views.category_delete, name='category_delete'),

    # 4. مدیریت سفارشات
    path('orders/', views.orders_manage, name='orders'),
    path('orders/<int:order_id>/', views.order_detail_admin, name='order_detail'),
    path('orders/status/<int:order_id>/', views.order_status_change, name='order_status_change'),
    path('orders/delete/<int:order_id>/', views.order_delete, name='order_delete'),

    # 5. مدیریت کاربران
    path('users/', views.users_manage, name='users'),
    path('users/<int:user_id>/', views.user_detail_admin, name='user_detail'),
    path('users/block/<int:user_id>/', views.user_block, name='user_block'),
    path('users/staff/<int:user_id>/', views.user_make_staff, name='user_make_staff'),

    # 6. مدیریت نظرات
    path('reviews/', views.reviews_manage, name='reviews'),
    path('reviews/approve/<int:review_id>/', views.review_approve, name='review_approve'),
    path('reviews/reject/<int:review_id>/', views.review_reject, name='review_reject'),
    path('reviews/bulk-approve/', views.review_bulk_approve, name='review_bulk_approve'),

    # 7. مدیریت کدهای تخفیف
    path('coupons/', views.coupons_manage, name='coupons'),
    path('coupons/add/', views.coupon_add, name='coupon_add'),
    path('coupons/edit/<int:coupon_id>/', views.coupon_edit, name='coupon_edit'),
    path('coupons/delete/<int:coupon_id>/', views.coupon_delete, name='coupon_delete'),

    # 8. موجودی کم
    path('reports-advanced/', views.reports_advanced, name='reports_advanced'),
    path('low-stock/', views.low_stock_products, name='low_stock'),

    # 9. گزارشات
    path('reports/', views.reports, name='reports'),
]