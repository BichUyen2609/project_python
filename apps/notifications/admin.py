# apps/notifications/admin.py
from django.contrib import admin
from .models import Notification

@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('title', 'recipient', 'sender', 'notification_type', 'is_read', 'created_at')
    list_filter = ('is_read', 'notification_type', 'created_at')
    search_fields = ('title', 'recipient__username', 'message')
    readonly_fields = ('created_at',)
    list_per_page = 20
    
    # Tạo màu sắc cho trạng thái Đã đọc/Chưa đọc
    def get_row_css(self, obj, index):
        if not obj.is_read:
            return 'font-weight-bold'
        return ''