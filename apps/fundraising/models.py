# apps/fundraising/models.py
from django.db import models
from django.contrib.auth.models import User
from datetime import date
from django.db.models import Sum
from apps.journeys.models import PatientProfile

class FundraisingCampaign(models.Model):
    STATUS_CHOICES = (
        ('draft', 'Bản nháp'),
        ('pending', 'Chờ duyệt'),
        ('active', 'Đang kêu gọi'),
        ('goal_reached', 'Đã đạt mục tiêu'),
        ('verifying', 'Đang xác thực minh bạch'),
        ('completed', 'Đã hoàn thành minh bạch'),
        ('closed', 'Đã đóng'),
        ('rejected', 'Bị từ chối'),
    )
    
    profile = models.ForeignKey(PatientProfile, on_delete=models.CASCADE, related_name='campaigns', verbose_name="Hành trình của bé")
    
    # --- Bước 1: Thông tin chung ---
    title = models.CharField(max_length=255, verbose_name="Tiêu đề chiến dịch")
    goal_amount = models.DecimalField(max_digits=12, decimal_places=0, verbose_name="Số tiền cần gây quỹ (VNĐ)")
    description = models.TextField(verbose_name="Mô tả chiến dịch")
    
    # --- Bước 2: Chi tiết y tế ---
    hospital_name = models.CharField(max_length=255, verbose_name="Bệnh viện điều trị", blank=True, null=True)
    doctor_name = models.CharField(max_length=255, verbose_name="Bác sĩ điều trị", blank=True, null=True)
    treatment_date = models.DateField(null=True, blank=True, verbose_name="Ngày phẫu thuật dự kiến")
    
    contact_phone = models.CharField(max_length=15, blank=True, verbose_name="Số điện thoại liên hệ")
    contact_email = models.EmailField(blank=True, verbose_name="Email liên hệ")
    
    # --- Bước 3: Tài liệu ---
    diagnosis_document = models.FileField(upload_to='campaign_documents/diagnosis/', verbose_name="Kết quả chẩn đoán", blank=True, null=True)
    cost_estimate_document = models.FileField(upload_to='campaign_documents/estimates/', verbose_name="Dự toán chi phí", blank=True, null=True)
    personal_id_document = models.FileField(upload_to='campaign_documents/ids/', verbose_name="Giấy tờ tùy thân", blank=True, null=True)
    child_photo = models.ImageField(upload_to='campaign_documents/child_photos/', blank=True, null=True, verbose_name="Hình ảnh đại diện bé")

    # --- [NEW] Thông tin tài khoản nhận tiền giải ngân (Dùng cho Payout) ---
    beneficiary_bank = models.CharField(max_length=100, blank=True, verbose_name="Ngân hàng thụ hưởng", help_text="VD: Vietcombank, MBBank")
    beneficiary_number = models.CharField(max_length=50, blank=True, verbose_name="Số tài khoản nhận tiền")
    beneficiary_name = models.CharField(max_length=100, blank=True, verbose_name="Tên chủ tài khoản")

    # --- Quản lý ---
    current_amount = models.DecimalField(max_digits=12, decimal_places=0, default=0, verbose_name="Số tiền đã quyên góp")
    end_date = models.DateField(null=True, blank=True, verbose_name="Ngày kết thúc")
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='draft')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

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

    # Tính tổng số tiền đã thực chi (chỉ tính những khoản đã Approved)
    @property
    def total_spent(self):
        total = self.expenses.filter(status='approved').aggregate(Sum('amount'))['amount__sum']
        return total if total else 0

    # Tính số tiền còn lại
    @property
    def remaining_balance(self):
        return self.current_amount - self.total_spent

    def __str__(self):
        return f"{self.title} ({self.get_status_display()})"


class Donation(models.Model):
    """
    Lưu thông tin về mỗi lượt quyên góp.
    Hỗ trợ tích hợp Webhook VietQR (Casso/SePay).
    """
    PAYMENT_METHOD_CHOICES = (
        ('vietqr', 'Chuyển khoản (VietQR)'), # Chính là bank_transfer nhưng tự động
        ('manual_bank', 'Chuyển khoản thủ công'),
        ('cod', 'Tiền mặt'),
    )

    PAYMENT_STATUS_CHOICES = (
        ('pending', 'Đang chờ chuyển khoản'), 
        ('success', 'Thành công'), 
        ('failed', 'Thất bại'),    
        ('cancelled', 'Đã hủy'),   
    )

    campaign = models.ForeignKey(FundraisingCampaign, on_delete=models.CASCADE, related_name='donations')
    
    # User (nếu đã login) hoặc Null (khách vãng lai)
    donor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Tài khoản nhà hảo tâm")
    
    # Thông tin người quyên góp (Lưu đè kể cả user để snapshot)
    donor_name = models.CharField(max_length=100, verbose_name="Tên hiển thị")
    donor_email = models.EmailField(max_length=255, blank=True, null=True, verbose_name="Email (Khách)")
    donor_phone = models.CharField(max_length=20, blank=True, null=True, verbose_name="SĐT (Khách)")
    
    amount = models.DecimalField(max_digits=12, decimal_places=0, verbose_name="Số tiền")
    message = models.TextField(blank=True, verbose_name="Lời nhắn")
    is_anonymous = models.BooleanField(default=False, verbose_name="Ẩn danh")
    
    # --- Payment Gateway Fields ---
    order_id = models.CharField(max_length=100, unique=True, null=True, blank=True, verbose_name="Mã đơn hàng (Order ID)")
    transaction_id = models.CharField(max_length=100, null=True, blank=True, verbose_name="Mã tham chiếu NH (FT...)")
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES, default='vietqr', verbose_name="Phương thức")
    status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending', verbose_name="Trạng thái")
    
    is_paid = models.BooleanField(default=False, verbose_name="Đã nhận tiền") 

    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if self.status == 'success':
            self.is_paid = True
        else:
            self.is_paid = False
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.order_id} - {self.amount} - {self.status}"

class CampaignPostVerification(models.Model):
    """
    Lưu trữ file hóa đơn, chứng từ gốc do Gia đình upload.
    """
    campaign = models.ForeignKey(FundraisingCampaign, on_delete=models.CASCADE, related_name='verifications')
    title = models.CharField(max_length=200, verbose_name="Tiêu đề chứng từ")
    description = models.TextField(blank=True, verbose_name="Ghi chú")
    document_file = models.FileField(upload_to='campaign_verifications/', verbose_name="File hóa đơn/Chứng từ")
    
    is_verified_by_admin = models.BooleanField(default=False, verbose_name="Admin đã xác thực file")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Chứng từ: {self.title}"


class CampaignExpense(models.Model):
    """
    Đóng vai trò là PayoutRequest (Yêu cầu giải ngân).
    """
    CATEGORY_CHOICES = (
        ('surgery', 'Chi phí phẫu thuật'),
        ('recovery', 'Hồi sức & Điều trị'),
        ('materials', 'Vật tư y tế'),
        ('testing', 'Xét nghiệm'),
        ('travel', 'Di chuyển & Ăn ở'),
        ('other', 'Chi phí khác'),
    )

    STATUS_CHOICES = (
        ('pending', 'Chờ duyệt'),           # Gia đình tạo, Admin chưa xem
        ('verified', 'Đã duyệt hồ sơ'),     # Admin xác nhận chứng từ OK
        ('approved', 'Đã chuyển tiền'),     # Admin đã chuyển khoản (Payout thành công)
        ('rejected', 'Từ chối'),            # Không hợp lệ
    )

    campaign = models.ForeignKey(FundraisingCampaign, on_delete=models.CASCADE, related_name='expenses')
    
    title = models.CharField(max_length=255, verbose_name="Khoản chi (VD: Phẫu thuật lần 1)")
    amount = models.DecimalField(max_digits=12, decimal_places=0, verbose_name="Số tiền chi")
    date = models.DateField(verbose_name="Ngày chi tiêu")
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES, verbose_name="Danh mục")
    
    proof_documents = models.ManyToManyField(CampaignPostVerification, blank=True, related_name='related_expenses', verbose_name="Chứng từ đính kèm")
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name="Trạng thái")
    note = models.TextField(blank=True, verbose_name="Ghi chú của Admin (Lý do từ chối/Mã giao dịch chi)")

    # Maker-Checker logic
    verifier = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='verified_expenses', verbose_name="Người kiểm tra (Maker)")
    approver = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_expenses', verbose_name="Người duyệt chi (Checker)")
    
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} - {self.amount}"