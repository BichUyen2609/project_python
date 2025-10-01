# apps/fundraising/models.py
from django.db import models
from apps.journeys.models import PatientProfile
from django.contrib.auth.models import User
from datetime import date


# Create your models here.
class FundraisingCampaign(models.Model):
    """
    Quản lý một chiến dịch gây quỹ cho một hồ sơ bệnh nhi.
    """
    STATUS_CHOICES = (
        ('pending', 'Chờ duyệt'),
        ('active', 'Đang kêu gọi'),
        ('goal_reached', 'Đã đạt mục tiêu'),
        ('verifying', 'Đang xác thực minh bạch'),
        ('completed', 'Đã hoàn thành minh bạch'),
        ('closed', 'Đã đóng'),
    )
    profile = models.ForeignKey(PatientProfile, on_delete=models.CASCADE, related_name='campaigns', verbose_name="Hành trình của bé")
    title = models.CharField(max_length=255, verbose_name="Tên chiến dịch")
    goal_amount = models.DecimalField(max_digits=12, decimal_places=0, verbose_name="Số tiền mục tiêu (VNĐ)")
    current_amount = models.DecimalField(max_digits=12, decimal_places=0, default=0, verbose_name="Số tiền đã quyên góp")
    description = models.TextField(verbose_name="Mô tả chiến dịch", help_text="Giải thích về chi phí dự kiến cho ca phẫu thuật/điều trị.")
    hospital_document = models.FileField(upload_to='campaign_documents/', verbose_name="Tài liệu xác nhận từ bệnh viện (báo giá, chỉ định mổ...)")
    end_date = models.DateField(verbose_name="Ngày kết thúc dự kiến")
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    
    @property
    def progress_percentage(self):
        """Tính toán phần trăm tiến độ gây quỹ."""
        if self.goal_amount > 0:
            return min(int((self.current_amount / self.goal_amount) * 100), 100)
        return 0

    @property
    def days_left(self):
        """Tính số ngày còn lại của chiến dịch."""
        delta = self.end_date - date.today()
        return max(0, delta.days)

    def __str__(self):
        return f"{self.title} cho bé {self.profile.nickname}"

class Donation(models.Model):
    """
    Lưu thông tin về mỗi lượt quyên góp.
    """
    campaign = models.ForeignKey(FundraisingCampaign, on_delete=models.CASCADE, related_name='donations')
    donor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Nhà hảo tâm (tài khoản)")
    donor_name = models.CharField(max_length=100, verbose_name="Tên nhà hảo tâm (hiển thị)")
    amount = models.DecimalField(max_digits=12, decimal_places=0, verbose_name="Số tiền quyên góp")
    message = models.TextField(blank=True, verbose_name="Lời nhắn động viên")
    is_anonymous = models.BooleanField(default=False, verbose_name="Quyên góp ẩn danh")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        name = "Một nhà hảo tâm ẩn danh" if self.is_anonymous else self.donor_name
        return f"{name} quyên góp {self.amount} cho {self.campaign.title}"

class CampaignPostVerification(models.Model):
    """
    Lưu trữ các hóa đơn, chứng từ sau khi chiến dịch kết thúc để đảm bảo minh bạch.
    """
    campaign = models.ForeignKey(FundraisingCampaign, on_delete=models.CASCADE, related_name='verifications')
    title = models.CharField(max_length=200, verbose_name="Tiêu đề (Vd: Hóa đơn viện phí đợt 1)")
    description = models.TextField(blank=True, verbose_name="Ghi chú")
    document_file = models.FileField(upload_to='campaign_verifications/', verbose_name="File hóa đơn/chứng từ")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Chứng từ '{self.title}' cho chiến dịch {self.campaign.title}"
