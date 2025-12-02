from django.db import models
from django.contrib.auth.models import User

class Notification(models.Model):
    # Các loại thông báo để hiển thị màu sắc/icon khác nhau
    
    TYPES = (
        ('comment', 'Bình luận'),   # Icon comment
        ('follow', 'Theo dõi'),     # Icon người
        ('like', 'Thích'),          # Icon tim
        ('system', 'Hệ thống'),     # Icon chuông/cảnh báo
    )

    # Người gửi (Ai đã like/comment? - Có thể null nếu là thông báo hệ thống)
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_notifications', null=True, blank=True, verbose_name="Người gửi")
    
    # Người nhận (Thông báo hiện cho ai?)
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications', verbose_name="Người nhận")
    
    title = models.CharField(max_length=255, verbose_name="Tiêu đề") # VD: Nguyễn Văn A đã bình luận...
    message = models.TextField(verbose_name="Nội dung rút gọn", blank=True)
    link = models.CharField(max_length=255, blank=True, null=True, verbose_name="Link liên kết") 
    
    notification_type = models.CharField(max_length=20, choices=TYPES, default='system')
    is_read = models.BooleanField(default=False, verbose_name="Đã xem")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at'] # Mới nhất lên đầu

    def __str__(self):
        return f"Thông báo cho {self.recipient.username}"