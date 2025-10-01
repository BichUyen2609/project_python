# apps/community/models.py
from django.db import models
from django.contrib.auth.models import User
from apps.journeys.models import PatientProfile, JournalEntry

# Create your models here.
# MODULE 3: CỘNG ĐỒNG HỖ TRỢ (DIỄN ĐÀN, SỰ KIỆN)
# Nơi các gia đình, chuyên gia và tình nguyện viên có thể trao đổi, chia sẻ.
# ==============================================================================

class ForumTopic(models.Model):
    """
    Các chủ đề lớn trong diễn đàn (vd: Kinh nghiệm chăm sóc, Hỏi đáp y khoa).
    """
    name = models.CharField(max_length=100, unique=True, verbose_name="Tên chủ đề")
    description = models.TextField(verbose_name="Mô tả ngắn")
    icon_class = models.CharField(max_length=50, blank=True, verbose_name="CSS class cho icon (vd: 'fa fa-heart')")

    def __str__(self):
        return self.name

class ForumPost(models.Model):
    """
    Một bài viết trong một chủ đề của diễn đàn.
    """
    topic = models.ForeignKey(ForumTopic, on_delete=models.CASCADE, related_name='posts', verbose_name="Chủ đề")
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='forum_posts', verbose_name="Tác giả")
    title = models.CharField(max_length=200, verbose_name="Tiêu đề bài viết")
    content = models.TextField(verbose_name="Nội dung")
    created_at = models.DateTimeField(auto_now_add=True)
    is_pinned = models.BooleanField(default=False, verbose_name="Ghim bài viết")

    class Meta:
        ordering = ['-is_pinned', '-created_at']

    def __str__(self):
        return self.title

class PostComment(models.Model):
    """
    Bình luận cho một bài viết trên diễn đàn hoặc một cập nhật nhật ký.
    """
    post = models.ForeignKey(ForumPost, on_delete=models.CASCADE, related_name='comments', null=True, blank=True, verbose_name="Bài viết diễn đàn")
    journal_entry = models.ForeignKey(JournalEntry, on_delete=models.CASCADE, related_name='comments', null=True, blank=True, verbose_name="Nhật ký hành trình")
    author = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="Người bình luận")
    content = models.TextField(verbose_name="Nội dung bình luận")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Bình luận của {self.author.username} lúc {self.created_at.strftime('%Y-%m-%d %H:%M')}"

class CommunityEvent(models.Model):
    """
    Model cho các sự kiện cộng đồng (vd: Buổi tư vấn, Gặp mặt gia đình).
    """
    EVENT_TYPE_CHOICES = (
        ('online', 'Trực tuyến'),
        ('offline', 'Trực tiếp'),
    )
    title = models.CharField(max_length=200, verbose_name="Tên sự kiện")
    description = models.TextField(verbose_name="Mô tả sự kiện")
    event_type = models.CharField(max_length=10, choices=EVENT_TYPE_CHOICES, verbose_name="Hình thức")
    start_time = models.DateTimeField(verbose_name="Thời gian bắt đầu")
    end_time = models.DateTimeField(verbose_name="Thời gian kết thúc")
    location = models.CharField(max_length=255, verbose_name="Địa điểm hoặc Link tham gia")
    organizer = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, limit_choices_to={'profile__user_type__in': ['expert', 'admin']})
    attendees = models.ManyToManyField(User, related_name='attended_events', blank=True, verbose_name="Người tham gia")
    max_attendees = models.PositiveIntegerField(null=True, blank=True, verbose_name="Số người tham gia tối đa")

    def __str__(self):
        return self.title

