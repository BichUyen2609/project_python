# ápps/users/models.py
from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver

# Create your models here.
# ==============================================================================
# MODULE QUẢN LÝ NGƯỜI DÙNG VÀ HỒ SƠ
# Mở rộng model User mặc định của Django để phân loại và lưu trữ thêm thông tin
# ==============================================================================

class UserProfile(models.Model):
    """
    Mở rộng User model để phân loại vai trò và lưu trữ thông tin bổ sung.
    Đây là model trung tâm để xử lý logic sau khi đăng ký tài khoản.
    """
    # --- Các lựa chọn cho vai trò ---
    USER_TYPE_CHOICES = (
        ('family', 'Gia đình bệnh nhi'),
        ('donor', 'Nhà hảo tâm'),
        ('volunteer', 'Tình nguyện viên'),
        ('expert', 'Chuyên gia/Bác sĩ'),
        ('admin', 'Quản trị viên'),
    )
    
    VERIFICATION_STATUS_CHOICES = (
        ('not_submitted', 'Chưa gửi xác minh'),
        ('pending', 'Đang chờ duyệt'),
        ('verified', 'Đã xác thực'),
        ('rejected', 'Bị từ chối'),
    )

    # --- Mối quan hệ và các trường thông tin ---
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    user_type = models.CharField(max_length=10, choices=USER_TYPE_CHOICES, default='donor', verbose_name="Vai trò")
    
    # Thông tin chung
    avatar = models.ImageField(upload_to='avatars/', default='avatars/default.png', verbose_name="Ảnh đại diện")
    phone_number = models.CharField(max_length=15, blank=True, verbose_name="Số điện thoại")
    
    # --- SÁNG TẠO: Thông tin dành riêng cho Chuyên gia/Bác sĩ ---
    # Sau khi đăng ký với vai trò "Chuyên gia/Bác sĩ", người dùng sẽ được chuyển đến
    # trang để upload các thông tin này.
    specialization = models.CharField(max_length=255, blank=True, verbose_name="Chuyên khoa")
    workplace = models.CharField(max_length=255, blank=True, verbose_name="Nơi công tác")
    verification_document = models.FileField(upload_to='expert_verifications/', blank=True, null=True, verbose_name="Tài liệu xác minh (bằng cấp, chứng chỉ)")
    verification_status = models.CharField(max_length=15, choices=VERIFICATION_STATUS_CHOICES, default='not_submitted', verbose_name="Trạng thái xác thực")

    def __str__(self):
        return f"{self.user.username} - {self.get_user_type_display()}"

# Tự động tạo UserProfile mỗi khi một User mới được tạo
@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.create(user=instance)

@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    instance.profile.save()
