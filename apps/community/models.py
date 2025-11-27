# apps/community/models.py
from django.db import models
from django.contrib.auth.models import User
from django.utils.text import slugify
from django.urls import reverse # [NEW] Để tạo link chính xác

# --- DANH SÁCH ĐỐI TƯỢNG (Dựa trên yêu cầu của bạn) ---
AUDIENCE_CHOICES = (
    ('all', 'Tất cả mọi người'),
    ('family', 'Gia đình bệnh nhi'),
    ('expert', 'Chuyên gia/Bác sĩ'),
    ('volunteer', 'Tình nguyện viên/Nhà hảo tâm'),
)

# --- PHẦN 1: CẤU TRÚC NHÓM (CẬP NHẬT LOGIC CHẶT CHẼ) ---

class CommunityGroup(models.Model):
    """
    Nhóm cộng đồng
    """
    PRIVACY_CHOICES = (
        ('public', 'Công khai (Ai cũng xem được)'),
        ('private', 'Riêng tư (Chỉ thành viên xem được)'),
    )

    name = models.CharField(max_length=100, verbose_name="Tên nhóm")
    slug = models.SlugField(unique=True, blank=True, max_length=255)
    description = models.TextField(verbose_name="Mô tả nhóm")
    location = models.CharField(max_length=100, blank=True, null=True, verbose_name="Địa điểm (nếu có)")
    
    cover_image = models.ImageField(upload_to='groups/', null=True, blank=True, verbose_name="Ảnh bìa nhóm")
    
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_groups', verbose_name="Người tạo")
    created_at = models.DateTimeField(auto_now_add=True)
    
    # [NEW] Cài đặt quyền riêng tư
    privacy = models.CharField(max_length=10, choices=PRIVACY_CHOICES, default='public', verbose_name="Quyền riêng tư")
    
    # [NEW] Nhóm chính thức của tổ chức hay nhóm tự phát?
    is_official = models.BooleanField(default=False, verbose_name="Nhóm chính thức")

    # [NEW] Đối tượng hướng đến của nhóm
    target_audience = models.CharField(max_length=20, choices=AUDIENCE_CHOICES, default='all', verbose_name="Đối tượng phù hợp")
    
    members = models.ManyToManyField(User, through='GroupMember', related_name='joined_groups')

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        # Giúp template lấy link dễ dàng: {{ group.get_absolute_url }}
        return reverse('community:group_detail', kwargs={'slug': self.slug})

    def __str__(self):
        return self.name
    
    @property
    def member_count(self):
        # Chỉ đếm thành viên đã được duyệt
        return self.members.filter(groupmember__status='approved').count()


class GroupMember(models.Model):
    """
    Thành viên trong nhóm (Có logic Duyệt thành viên)
    """
    ROLE_CHOICES = (
        ('admin', 'Quản trị viên'),
        ('member', 'Thành viên'),
    )
    # [IMPORTANT] Trạng thái để phục vụ việc duyệt vào nhóm
    STATUS_CHOICES = (
        ('pending', 'Chờ duyệt'),
        ('approved', 'Đã tham gia'),
        ('banned', 'Bị chặn'),
    )

    group = models.ForeignKey(CommunityGroup, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='member')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('group', 'user')
        verbose_name = "Thành viên nhóm"

    def __str__(self):
        return f"{self.user.username} - {self.group.name} ({self.status})"


# --- PHẦN 2: DIỄN ĐÀN & BÀI VIẾT ---

class ForumTopic(models.Model):
    """Chủ đề chung"""
    name = models.CharField(max_length=100, unique=True, verbose_name="Tên chủ đề")
    slug = models.SlugField(unique=True, blank=True)
    description = models.TextField(verbose_name="Mô tả ngắn")
    icon_class = models.CharField(max_length=50, default="fas fa-comments", verbose_name="Icon FontAwesome")
    color = models.CharField(max_length=20, default="#00897b", verbose_name="Màu chủ đạo")

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name
    
    def post_count(self):
        return self.posts.filter(status='published').count()


class ForumPost(models.Model):
    """Bài viết: Thuộc Chủ đề HOẶC Nhóm"""
    STATUS_CHOICES = (
        ('draft', 'Nháp'),
        ('pending', 'Chờ duyệt'),
        ('published', 'Đã xuất bản'),
        ('rejected', 'Từ chối'),
    )

    topic = models.ForeignKey(ForumTopic, on_delete=models.CASCADE, related_name='posts', null=True, blank=True, verbose_name="Chủ đề")
    group = models.ForeignKey(CommunityGroup, on_delete=models.CASCADE, related_name='posts', null=True, blank=True, verbose_name="Nhóm")
    
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='forum_posts', verbose_name="Tác giả")
    title = models.CharField(max_length=200, verbose_name="Tiêu đề")
    slug = models.SlugField(unique=True, blank=True, max_length=255)
    
    summary = models.TextField(verbose_name="Tóm tắt", blank=True, null=True, max_length=500)
    content = models.TextField(verbose_name="Nội dung")
    
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending', verbose_name="Trạng thái")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    views = models.PositiveIntegerField(default=0)
    likes = models.ManyToManyField(User, related_name='liked_posts', blank=True)
    is_pinned = models.BooleanField(default=False)

    class Meta:
        ordering = ['-is_pinned', '-created_at']

    def save(self, *args, **kwargs):
        if not self.slug:
            base_text = self.title if self.title else str(self.content)[:50]
            base_slug = slugify(base_text)
            slug = base_slug
            counter = 1
            while ForumPost.objects.filter(slug=slug).exists():
                slug = f'{base_slug}-{counter}'
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('community:post_detail', kwargs={'slug': self.slug})

    def __str__(self):
        return self.title
    
    @property
    def total_likes(self):
        return self.likes.count()
    
    @property
    def total_comments(self):
        return self.comments.count()


class PostComment(models.Model):
    """Bình luận (Hỗ trợ cấp bậc cha-con)"""
    post = models.ForeignKey(ForumPost, on_delete=models.CASCADE, related_name='comments', null=True, blank=True)
    # Lưu ý: Cần đảm bảo app 'journeys' đã tồn tại nếu dùng ForeignKey này
    journal_entry = models.ForeignKey('journeys.JournalEntry', on_delete=models.CASCADE, related_name='comments', null=True, blank=True)
    
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='replies')
    content = models.TextField(verbose_name="Nội dung")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Comment by {self.author.username}"


class UserFollow(models.Model):
    """Theo dõi tác giả"""
    follower = models.ForeignKey(User, related_name='following', on_delete=models.CASCADE)
    followed_user = models.ForeignKey(User, related_name='followers', on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('follower', 'followed_user')


# --- PHẦN 3: SỰ KIỆN (CÓ PHÂN LOẠI ĐỐI TƯỢNG) ---

class CommunityEvent(models.Model):
    """Sự kiện cộng đồng"""
    EVENT_TYPE_CHOICES = (
        ('online', 'Trực tuyến'),
        ('offline', 'Trực tiếp'),
    )
    
    title = models.CharField(max_length=200, verbose_name="Tên sự kiện")
    description = models.TextField()
    event_type = models.CharField(max_length=10, choices=EVENT_TYPE_CHOICES, default='online')
    
    # [NEW] Sự kiện này dành cho ai?
    target_audience = models.CharField(max_length=20, choices=AUDIENCE_CHOICES, default='all', verbose_name="Dành cho")

    start_time = models.DateTimeField(verbose_name="Thời gian bắt đầu")
    end_time = models.DateTimeField(verbose_name="Thời gian kết thúc")
    
    location = models.CharField(max_length=255, verbose_name="Địa điểm/Link họp")
    speaker = models.CharField(max_length=100, verbose_name="Diễn giả", blank=True, null=True)
    max_attendees = models.PositiveIntegerField(default=50, verbose_name="Số lượng tối đa")
    
    organizer = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, verbose_name="Người tổ chức")
    attendees = models.ManyToManyField(User, related_name='attended_events', blank=True, verbose_name="Danh sách đăng ký")
    thumbnail = models.ImageField(upload_to='events/', null=True, blank=True)

    def __str__(self):
        return self.title
    
    def get_absolute_url(self):
        return reverse('community:event_detail', kwargs={'pk': self.pk})

    @property
    def current_attendees_count(self):
        return self.attendees.count()
    
    @property
    def is_full(self):
        return self.attendees.count() >= self.max_attendees