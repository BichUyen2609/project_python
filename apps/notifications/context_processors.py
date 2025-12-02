from .models import Notification

def notifications_processor(request):
    if request.user.is_authenticated:
        # Đếm số tin chưa đọc
        unread_count = Notification.objects.filter(recipient=request.user, is_read=False).count()
        # Lấy 8 thông báo mới nhất để hiện trong popup
        recent_notifications = Notification.objects.filter(recipient=request.user).select_related('sender__profile')[:8]
        
        return {
            'notification_count': unread_count,
            'popup_notifications': recent_notifications
        }
    return {
        'notification_count': 0,
        'popup_notifications': []
    }