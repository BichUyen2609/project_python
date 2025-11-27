# apps/community/models.py
from django.db import models
from django.contrib.auth.models import User
from django.utils.text import slugify
from apps.journeys.models import JournalEntry

class ForumTopic(models.Model):
    """Chủ đề diễn đàn (VD: Kinh nghiệm, Hỏi đáp...)"""
    name = models.CharField(max_length=100, unique=True, verbose_name="Tên chủ đề")
    slug = models.SlugField(unique=True, blank=True)
    description = models.TextField(verbose_name="Mô tả ngắn")
    # Lưu class icon (vd: 'fas fa-heart') hoặc ảnh minh họa
    icon_class = models.CharField(max_length=50, default="fas fa-comments", verbose_name="Icon FontAwesome")
    color = models.CharField(max_length=20, default="#00897b", verbose_name="Màu chủ đạo (Hex)")

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

class ForumPost(models.Model):
    """Bài viết trong diễn đàn"""
    topic = models.ForeignKey(ForumTopic, on_delete=models.CASCADE, related_name='posts', verbose_name="Chủ đề")
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='forum_posts', verbose_name="Tác giả")
    title = models.CharField(max_length=200, verbose_name="Tiêu đề")
    content = models.TextField(verbose_name="Nội dung")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Các trường thống kê hiển thị ra ngoài
    views = models.PositiveIntegerField(default=0, verbose_name="Lượt xem")
    likes = models.ManyToManyField(User, related_name='liked_posts', blank=True, verbose_name="Người thích")
    is_pinned = models.BooleanField(default=False, verbose_name="Ghim bài")

    class Meta:
        ordering = ['-is_pinned', '-created_at']

    def __str__(self):
        return self.title
        
    @property
    def total_likes(self):
        return self.likes.count()

    @property
    def total_comments(self):
        return self.comments.count()

class PostComment(models.Model):
    """Bình luận"""
    post = models.ForeignKey(ForumPost, on_delete=models.CASCADE, related_name='comments', null=True, blank=True)
    journal_entry = models.ForeignKey(JournalEntry, on_delete=models.CASCADE, related_name='comments', null=True, blank=True)
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    content = models.TextField(verbose_name="Nội dung")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Comment by {self.author.username}"

class CommunityEvent(models.Model):
    """Sự kiện cộng đồng"""
    EVENT_TYPE_CHOICES = (
        ('online', 'Trực tuyến'),
        ('offline', 'Trực tiếp'),
    )
    title = models.CharField(max_length=200, verbose_name="Tên sự kiện")
    description = models.TextField()
    event_type = models.CharField(max_length=10, choices=EVENT_TYPE_CHOICES, default='online')
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    location = models.CharField(max_length=255, verbose_name="Địa điểm/Link")
    organizer = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    attendees = models.ManyToManyField(User, related_name='attended_events', blank=True)
    thumbnail = models.ImageField(upload_to='events/', null=True, blank=True, verbose_name="Ảnh bìa")

    def __str__(self):
        return self.title