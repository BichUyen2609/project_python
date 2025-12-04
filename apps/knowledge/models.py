#apps/knowledge/models.py
from django.db import models
from django.contrib.auth.models import User
from django.utils.text import slugify
from django.urls import reverse
import math

# ==============================================================================
# 1. DANH MỤC KIẾN THỨC (Category)
# ==============================================================================

class KnowledgeCategory(models.Model):
    """
    Danh mục kiến thức (VD: Tài liệu y khoa, Video hướng dẫn, Kinh nghiệm,...)
    Giúp Admin tự động thêm/sửa danh mục mà không cần sửa code.
    """
    name = models.CharField(max_length=100, unique=True, verbose_name="Tên danh mục")
    slug = models.SlugField(unique=True, blank=True, max_length=255)
    description = models.TextField(verbose_name="Mô tả ngắn", blank=True)
    
    # Icon và màu sắc để hiển thị đẹp như giao diện (VD: fas fa-book-medical)
    icon_class = models.CharField(max_length=50, default="fas fa-book", verbose_name="Icon FontAwesome")
    color = models.CharField(max_length=20, default="#00897b", verbose_name="Màu chủ đạo (Hex)")
    
    # Sắp xếp thứ tự hiển thị
    order = models.PositiveIntegerField(default=0, verbose_name="Thứ tự hiển thị")

    class Meta:
        ordering = ['order', 'name']
        verbose_name = "Danh mục kiến thức"
        verbose_name_plural = "Danh mục kiến thức"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


# ==============================================================================
# 2. BÀI VIẾT KIẾN THỨC (Article)
# ==============================================================================

class KnowledgeArticle(models.Model):
    """
    Bài viết chuyên sâu từ chuyên gia/bác sĩ.
    """
    STATUS_CHOICES = (
        ('draft', 'Nháp'),
        ('published', 'Đã xuất bản'),
    )

    category = models.ForeignKey(KnowledgeCategory, on_delete=models.CASCADE, related_name='articles', verbose_name="Danh mục")
    
    # Tác giả thường là Chuyên gia hoặc Admin
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='knowledge_articles', verbose_name="Tác giả")
    
    title = models.CharField(max_length=200, verbose_name="Tiêu đề")
    slug = models.SlugField(unique=True, blank=True, max_length=255)
    
    # Tóm tắt hiển thị trên thẻ (Card)
    summary = models.TextField(verbose_name="Tóm tắt", max_length=500)
    content = models.TextField(verbose_name="Nội dung chi tiết") # Nên dùng CKEditor
    
    thumbnail = models.ImageField(upload_to='knowledge/thumbnails/', null=True, blank=True, verbose_name="Ảnh bìa")
    
    # Tags (VD: #chamsoc, #phauthuat) - Lưu dạng text đơn giản phân cách bằng dấu phẩy
    tags = models.CharField(max_length=200, blank=True, verbose_name="Tags (cách nhau bằng dấu phẩy)")
    
    # Metadata
    views = models.PositiveIntegerField(default=0, verbose_name="Lượt xem")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='draft', verbose_name="Trạng thái")
    is_featured = models.BooleanField(default=False, verbose_name="Bài viết nổi bật")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-is_featured', '-created_at'] # Bài nổi bật lên đầu, sau đó đến bài mới nhất
        verbose_name = "Bài viết kiến thức"

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.title)
            slug = base_slug
            counter = 1
            while KnowledgeArticle.objects.filter(slug=slug).exists():
                slug = f'{base_slug}-{counter}'
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('knowledge:article_detail', kwargs={'slug': self.slug})

    def __str__(self):
        return self.title
    
    @property
    def reading_time(self):
        """Tính thời gian đọc ước lượng (giả sử 200 từ/phút)"""
        word_count = len(self.content.split())
        read_time = math.ceil(word_count / 200) 
        return read_time if read_time > 0 else 1


# ==============================================================================
# 3. VIDEO HƯỚNG DẪN
# ==============================================================================


class KnowledgeVideo(models.Model):
    """
    Video hướng dẫn (Link Youtube/Vimeo).
    """
    category = models.ForeignKey(KnowledgeCategory, on_delete=models.SET_NULL, null=True, blank=True, related_name='videos', verbose_name="Danh mục")
    
    # [THÊM MỚI] Trường này để biết ai là người đăng video
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='knowledge_videos', verbose_name="Người đăng")
    
    title = models.CharField(max_length=200, verbose_name="Tiêu đề video")
    slug = models.SlugField(unique=True, blank=True, max_length=255)
    
    speaker = models.CharField(max_length=100, verbose_name="Diễn giả (VD: BS. Trần Văn Nam)")
    video_url = models.URLField(verbose_name="Link Video (Youtube)", help_text="Nhập link Youtube đầy đủ")
    
    thumbnail = models.ImageField(upload_to='knowledge/video_thumbs/', null=True, blank=True, verbose_name="Ảnh bìa video")
    
    duration = models.CharField(max_length=20, verbose_name="Thời lượng (VD: 05:30)", help_text="Nhập text hiển thị thời lượng")
    views = models.PositiveIntegerField(default=0, verbose_name="Lượt xem")
    
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Video hướng dẫn"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title
    
    def get_embed_url(self):
        """
        Chuyển link Youtube thường thành link Embed an toàn.
        Ví dụ: https://www.youtube.com/watch?v=ABC thành https://www.youtube.com/embed/ABC
        """
        import re
        
        # Regex để tìm Video ID từ nhiều định dạng link khác nhau (watch?v=, youtu.be/, embed/)
        video_id_match = re.search(r'(?<=v=)[\w-]+|(?<=youtu\.be\/)[\w-]+', self.video_url)
        
        video_id = None
        if video_id_match:
            video_id = video_id_match.group(0)
        else:
            # Nếu link đã ở dạng embed rồi (fallback)
            if "youtube.com/embed/" in self.video_url:
                 return self.video_url
            
        if video_id:
            # Thêm ?rel=0 để tắt video gợi ý không liên quan sau khi phát và bật phát tự động
            return f"https://www.youtube.com/embed/{video_id}?rel=0"
            
        return self.video_url # Trả về link gốc nếu không tìm thấy ID


# ==============================================================================
# 4. LIÊN KẾT NHANH (Sidebar)
# ==============================================================================

class QuickLink(models.Model):
    """
    Các liên kết hiển thị ở cột bên phải (VD: Danh sách bệnh viện, Số cấp cứu...)
    """
    title = models.CharField(max_length=200, verbose_name="Tiêu đề liên kết")
    url = models.URLField(verbose_name="Đường dẫn")
    order = models.PositiveIntegerField(default=0, verbose_name="Thứ tự")
    is_active = models.BooleanField(default=True, verbose_name="Hiển thị")

    class Meta:
        ordering = ['order']
        verbose_name = "Liên kết nhanh"

    def __str__(self):
        return self.title