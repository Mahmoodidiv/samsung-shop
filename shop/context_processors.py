from .models import Cart


def cart_count(request):
    """ارسال تعداد آیتم‌های سبد خرید به تمام تمپلیت‌ها"""
    if request.user.is_authenticated:
        cart = Cart.objects.filter(user=request.user).first()
    else:
        session_key = request.session.session_key
        if session_key:
            cart = Cart.objects.filter(session_key=session_key).first()
        else:
            cart = None

    if cart:
        return {'cart_count': cart.total_items}
    return {'cart_count': 0}