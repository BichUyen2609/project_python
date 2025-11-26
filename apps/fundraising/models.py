# apps/fundraising/models.py
from django.db import models
from apps.journeys.models import PatientProfile
from django.contrib.auth.models import User
from datetime import date

class FundraisingCampaign(models.Model):
    """
    Quản lý một chiến dịch gây quỹ cho một hồ sơ bệnh nhi.
    ĐÃ ĐƯỢC CẬP NHẬT để phù hợp với quy trình tạo nhiều bước.
    """
    STATUS_CHOICES = (
        ('pending', 'Chờ duyệt'),
        ('active', 'Đang kêu gọi'),
        ('goal_reached', 'Đã đạt mục tiêu'),
        ('verifying', 'Đang xác thực minh bạch'),
        ('completed', 'Đã hoàn thành minh bạch'),
        ('closed', 'Đã đóng'),
    )
    
    # --- Mối quan hệ ---
    profile = models.ForeignKey(PatientProfile, on_delete=models.CASCADE, related_name='campaigns', verbose_name="Hành trình của bé")
    
    # --- Bước 1: Thông tin chiến dịch ---
    title = models.CharField(max_length=255, verbose_name="Tiêu đề chiến dịch")
    goal_amount = models.DecimalField(max_digits=12, decimal_places=0, verbose_name="Số tiền cần gây quỹ (VNĐ)")
    description = models.TextField(verbose_name="Mô tả chiến dịch (Câu chuyện và lý do gây quỹ)")
    
    # --- Bước 2: Chi tiết y tế & Liên hệ ---
    # Ghi chú: Bệnh viện và Bác sĩ sẽ lấy từ PatientProfile, nhưng ta cho phép ghi đè thông tin liên hệ riêng cho chiến dịch
    contact_phone = models.CharField(max_length=15, blank=True, verbose_name="Số điện thoại liên hệ")
    contact_email = models.EmailField(blank=True, verbose_name="Email liên hệ")
    
    # --- Bước 3: Tài liệu xác thực (thay thế hospital_document cũ) ---
    diagnosis_document = models.FileField(upload_to='campaign_documents/diagnosis/', default='campaign_documents/default.pdf', verbose_name="1. Kết quả chẩn đoán từ bác sĩ")
    cost_estimate_document = models.FileField(upload_to='campaign_documents/estimates/', default='campaign_documents/default.pdf', verbose_name="2. Dự toán chi phí từ bệnh viện")
    personal_id_document = models.FileField(upload_to='campaign_documents/ids/', default='campaign_documents/default.pdf', verbose_name="3. Giấy tờ tùy thân của người đại diện")

    child_photo = models.ImageField(upload_to='campaign_documents/child_photos/', blank=True, null=True, verbose_name="4. Hình ảnh của bé")
    # --- Thông tin quản lý ---
    current_amount = models.DecimalField(max_digits=12, decimal_places=0, default=0, verbose_name="Số tiền đã quyên góp")
    end_date = models.DateField(null=True, blank=True, verbose_name="Ngày kết thúc dự kiến") # Sẽ được admin điền khi duyệt
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    
    @property
    def progress_percentage(self):
        if self.goal_amount > 0:
            return min(int((self.current_amount / self.goal_amount) * 100), 100)
        return 0

    @property
    def days_left(self):
        if not self.end_date:
            return 0
        delta = self.end_date - date.today()
        return max(0, delta.days)

    def __str__(self):
        return f"{self.title} cho bé {self.profile.nickname}"

class Donation(models.Model):
    """
    Lưu thông tin về mỗi lượt quyên góp. (Không thay đổi)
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
    Lưu trữ các hóa đơn, chứng từ sau khi chiến dịch kết thúc để đảm bảo minh bạch. (Không thay đổi)
    """
    campaign = models.ForeignKey(FundraisingCampaign, on_delete=models.CASCADE, related_name='verifications')
    title = models.CharField(max_length=200, verbose_name="Tiêu đề (Vd: Hóa đơn viện phí đợt 1)")
    description = models.TextField(blank=True, verbose_name="Ghi chú")
    document_file = models.FileField(upload_to='campaign_verifications/', verbose_name="File hóa đơn/chứng từ")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Chứng từ '{self.title}' cho chiến dịch {self.campaign.title}"