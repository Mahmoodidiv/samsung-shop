from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.conf import settings
from .models import Notification


def send_email_notification(user, subject, template_name, context):
    """ارسال ایمیل با قالب زیبا"""
    try:
        context['user'] = user
        context['site_name'] = 'فروشگاه محمودی'

        # رندر قالب HTML
        html_message = render_to_string(f'shop/emails/{template_name}.html', context)
        plain_message = strip_tags(html_message)

        send_mail(
            subject=subject,
            message=plain_message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            html_message=html_message,
            fail_silently=False,
        )
        return True
    except Exception as e:
        print(f"❌ خطا در ارسال ایمیل: {e}")
        return False


def create_notification(user, notification_type, title, message, link=None, send_email=True):
    """ایجاد اعلان و ارسال ایمیل"""
    try:
        notification = Notification.objects.create(
            user=user,
            type=notification_type,
            title=title,
            message=message,
            link=link,
        )

        if send_email and user.email:
            # ارسال ایمیل
            context = {
                'title': title,
                'message': message,
                'link': link,
            }
            success = send_email_notification(
                user,
                subject=f'🔔 {title} - فروشگاه محمودی',
                template_name='notification',
                context=context
            )
            if success:
                notification.is_sent = True
                notification.save()

        return notification
    except Exception as e:
        print(f"❌ خطا در ایجاد اعلان: {e}")
        return None


def send_order_confirmation(order):
    """ارسال ایمیل تایید سفارش با قالب زیبا"""
    context = {
        'title': f'✅ تایید سفارش #{order.order_number}',
        'order': order,
        'message': f'سفارش شما با موفقیت ثبت شد.\nمبلغ کل: {int(order.total_price):,} تومان',
    }
    return send_email_notification(
        order.user,
        subject=f'✅ تایید سفارش #{order.order_number} - فروشگاه محمودی',
        template_name='order_confirmation',
        context=context
    )


def send_order_status_update(order):
    """ارسال ایمیل تغییر وضعیت سفارش"""
    context = {
        'title': f'📦 تغییر وضعیت سفارش #{order.order_number}',
        'order': order,
        'message': f'وضعیت سفارش شما به "{order.get_status_display()}" تغییر کرد.',
        'link': f'/order/{order.order_number}/',
    }
    return send_email_notification(
        order.user,
        subject=f'📦 تغییر وضعیت سفارش #{order.order_number} - فروشگاه محمودی',
        template_name='order_status_update',
        context=context
    )