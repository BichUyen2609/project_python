# apps/knowledge/models.py
from django.db import models
from django.contrib.auth.models import User


# Create your models here.
# ==============================================================================
# MODULE 4: NGÂN HÀNG KIẾN THỨC
# Các bài viết, video, tài liệu y khoa từ chuyên gia.
# ==============================================================================

class KnowledgeArticle(models.Model):
    """
    Bài viết kiến thức được viết bởi chuyên gia hoặc quản trị viên.
    """
    CATEGORY_CHOICES = (
        ('care', 'Chăm sóc sau phẫu thuật'),
        ('nutrition', 'Dinh dưỡng cho trẻ'),
        ('psychology', 'Hỗ trợ tâm lý'),
        ('medical_info', 'Thông tin y khoa'),
    )
    author = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'profile__user_type__in': ['expert', 'admin']})
    title = models.CharField(max_length=200, verbose_name="Tiêu đề")
    content = models.TextField(verbose_name="Nội dung")
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, verbose_name="Chủ đề")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return self.title

class KnowledgeVideo(models.Model):
    """
    Video hướng dẫn trong Ngân hàng Kiến thức.
    """
    title = models.CharField(max_length=200, verbose_name="Tiêu đề video")
    speaker = models.CharField(max_length=100, verbose_name="Diễn giả (BS. Trần Văn Nam)")
    video_url = models.URLField(verbose_name="Đường dẫn video (YouTube, Vimeo...)")
    duration_in_seconds = models.PositiveIntegerField(verbose_name="Thời lượng (giây)")
    upload_date = models.DateField(auto_now_add=True)

    def __str__(self):
        return self.title