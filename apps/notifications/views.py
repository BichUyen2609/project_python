from django.shortcuts import redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from .models import Notification

@login_required
def mark_as_read(request, pk):
    # Lấy thông báo, đảm bảo đúng người nhận mới được đọc
    notification = get_object_or_404(Notification, pk=pk, recipient=request.user)
    
    # Đánh dấu đã đọc
    if not notification.is_read:
        notification.is_read = True
        notification.save()
    
    # Chuyển hướng đến link đích
    if notification.link:
        return redirect(notification.link)
    
    # Nếu không có link thì reload trang cũ
    return redirect(request.META.get('HTTP_REFERER', '/'))

@login_required
def mark_all_read(request):
    Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
    return redirect(request.META.get('HTTP_REFERER', '/'))