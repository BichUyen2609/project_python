# apps/journeys/models.py
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import date
from django.db.models import Count

# Create your models here.
# ==============================================================================
# MODULE 1: HỒ SƠ "HÀNH TRÌNH CỦA BÉ"
# Trái tim của nền tảng, nơi lưu trữ toàn bộ thông tin và nhật ký của bệnh nhi.
# ==============================================================================

class PatientProfile(models.Model):
    """
    Lưu trữ thông tin chi tiết về hành trình của mỗi bệnh nhi.
    Model này tương ứng với quy trình "Tạo Hành Trình Mới" gồm 4 bước trong ảnh.
    """
    # --- Định nghĩa các lựa chọn (choices) ---
    CONDITION_CHOICES = [
        ('thong_lien_that', 'Thông liên thất'),
        ('thong_lien_nhi', 'Thông liên nhĩ'),
        ('tu_chung_fallot', 'Tứ chứng Fallot'),
        ('hep_van_dmc', 'Hẹp van động mạch chủ'),
        ('con_ong_dong_mach', 'Còn ống động mạch'),
        ('chuyen_vi_dmd', 'Chuyển vị đại động mạch'),
        ('khac', 'Khác (ghi rõ trong mô tả)'),
    ]

    PROVINCE_CHOICES = [
        # (Thêm danh sách các tỉnh thành Việt Nam tại đây để gọn gàng hơn)
        'An Giang', 'Bà Rịa - Vũng Tàu', 'Bắc Giang', 'Bắc Kạn', 'Bạc Liêu', 'Bắc Ninh', 'Bến Tre', 'Bình Định', 'Bình Dương', 'Bình Phước', 'Bình Thuận', 'Cà Mau', 'Cần Thơ', 'Cao Bằng', 'Đà Nẵng', 'Đắk Lắk', 'Đắk Nông', 'Điện Biên', 'Đồng Nai', 'Đồng Tháp', 'Gia Lai', 'Hà Giang', 'Hà Nam', 'Hà Nội', 'Hà Tĩnh', 'Hải Dương', 'Hải Phòng', 'Hậu Giang', 'Hòa Bình', 'Hưng Yên', 'Khánh Hòa', 'Kiên Giang', 'Kon Tum', 'Lai Châu', 'Lâm Đồng', 'Lạng Sơn', 'Lào Cai', 'Long An', 'Nam Định', 'Nghệ An', 'Ninh Bình', 'Ninh Thuận', 'Phú Thọ', 'Phú Yên', 'Quảng Bình', 'Quảng Nam', 'Quảng Ngãi', 'Quảng Ninh', 'Quảng Trị', 'Sóc Trăng', 'Sơn La', 'Tây Ninh', 'Thái Bình', 'Thái Nguyên', 'Thanh Hóa', 'Thừa Thiên Huế', 'Tiền Giang', 'TP Hồ Chí Minh', 'Trà Vinh', 'Tuyên Quang', 'Vĩnh Long', 'Vĩnh Phúc', 'Yên Bái'
    ]

    PRIVACY_CHOICES = [
        ('public', 'Công khai - Mọi người có thể xem'),
        ('community', 'Cộng đồng - Chỉ thành viên đã đăng nhập'),
        ('private', 'Riêng tư - Chỉ người được mời theo dõi'),
    ]

    TREATMENT_STATUS_CHOICES = [
        ('preparing', 'Chuẩn bị phẫu thuật'),
        ('treating', 'Đang điều trị'),
        ('recovering', 'Hồi phục sau mổ'),
        ('success', 'Phẫu thuật thành công'),
        ('stable', 'Tình trạng ổn định'),
    ]

    # --- Mối quan hệ ---
    family_user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='patient_profile', verbose_name="Tài khoản gia đình")

    # --- Step 1: Thông tin cơ bản ---
    nickname = models.CharField(max_length=100, verbose_name="Tên hoặc biệt danh của bé")
    date_of_birth = models.DateField(verbose_name="Ngày sinh")
    profile_image = models.ImageField(upload_to='patient_profiles/', blank=True, null=True, verbose_name="Ảnh của bé")
    location = models.CharField(max_length=100, choices=[(p, p) for p in PROVINCE_CHOICES], verbose_name="Địa điểm (Tỉnh/Thành phố)")
    condition_category = models.CharField(max_length=50, choices=CONDITION_CHOICES, verbose_name="Tình trạng bệnh lý")
    condition_details = models.TextField(verbose_name="Mô tả chi tiết về tình trạng bệnh", help_text="Giải thích thêm nếu chọn 'Khác' hoặc muốn cung cấp thông tin rõ hơn.", blank=True)
    story = models.TextField(verbose_name="Câu chuyện của bé và gia đình", blank=True)

    # --- Step 2: Chi tiết điều trị ---
    hospital_name = models.CharField(max_length=200, blank=True, verbose_name="Bệnh viện điều trị")
    doctor_name = models.CharField(max_length=100, blank=True, verbose_name="Bác sĩ điều trị")
    medical_documents = models.FileField(
        upload_to='medical_documents/', 
        blank=True, 
        null=True, 
        verbose_name="Tài liệu y tế (tùy chọn)",
        help_text="Tải lên các giấy tờ như kết quả xét nghiệm, chẩn đoán của bác sĩ để tăng tính xác thực cho hồ sơ."
    )
    
    # --- Step 3: Cài đặt riêng tư & hỗ trợ ---
    privacy_level = models.CharField(max_length=10, choices=PRIVACY_CHOICES, default='public', verbose_name="Mức độ riêng tư")
    allow_donations = models.BooleanField(default=True, verbose_name="Cho phép khởi tạo chiến dịch gây quỹ")
    # Tên trường này là "allow_community_support" chứ không phải "allow_messaging"
    allow_community_support = models.BooleanField(default=True, verbose_name="Cho phép nhận tin nhắn và lời động viên")

    # --- Thông tin quản lý ---
    treatment_status = models.CharField(max_length=20, choices=TREATMENT_STATUS_CHOICES, default='preparing', verbose_name="Trạng thái điều trị")
    is_featured = models.BooleanField(default=False, verbose_name="Đánh dấu là Hành trình nổi bật")
    created_at = models.DateTimeField(auto_now_add=True)
    is_verified_by_admin = models.BooleanField(default=False, verbose_name="Hồ sơ đã được quản trị viên xác thực")

    # --- Các thuộc tính (properties) để tính toán dữ liệu động ---
    @property
    def age_display(self):
        """Tính toán tuổi của bé để hiển thị (vd: 3 tuổi, 6 tháng tuổi)"""
        today = date.today()
        age_in_days = (today - self.date_of_birth).days
        if age_in_days >= 365:
            years = age_in_days // 365
            return f"{years} tuổi"
        elif age_in_days >= 30:
            months = age_in_days // 30
            return f"{months} tháng tuổi"
        else:
            return f"{age_in_days} ngày tuổi"

    @property
    def supporter_count(self):
        """Đếm số lượng người hỗ trợ (nhà hảo tâm + người theo dõi)."""
        from apps.fundraising.models import Donation
        campaign_ids = self.campaigns.values_list('id', flat=True)
        donors_count = Donation.objects.filter(campaign_id__in=campaign_ids).values('donor').distinct().count()
        return donors_count
    
    @property
    def active_campaign(self):
        """Lấy chiến dịch gây quỹ đang hoạt động gần nhất."""
        return self.campaigns.filter(status='active').order_by('-created_at').first()

    def __str__(self):
        return f"Hành trình của bé {self.nickname}"
    @property
    def latest_update_timestamp(self):
        """Lấy thời gian của bài đăng nhật ký gần nhất."""
        latest_entry = self.journal_entries.order_by('-created_at').first()
        if latest_entry:
            return latest_entry.created_at
        return self.created_at # Fallback: trả về ngày tạo hồ sơ nếu chưa có nhật ký

    def __str__(self):
        return f"Hành trình của bé {self.nickname}"
    @property
    def total_engagement_count(self):
        """Tính tổng số lượt tương tác (like + comment) trên tất cả các bài nhật ký."""
        total_likes = self.journal_entries.aggregate(total=Count('likes'))['total'] or 0
        total_comments = self.journal_entries.aggregate(total=Count('comments'))['total'] or 0
        return total_likes + total_comments

    @property
    def unique_commenters_count(self):
        """
        Đếm số lượng người dùng DUY NHẤT đã bình luận,
        LOẠI TRỪ chính chủ sở hữu của hành trình.
        """
        journal_entry_ids = self.journal_entries.values_list('id', flat=True)
        from apps.community.models import PostComment
        
        # Lấy danh sách người bình luận, loại trừ chính mình
        commenters = PostComment.objects.filter(
            journal_entry_id__in=journal_entry_ids
        ).exclude(
            author=self.family_user  # <-- ĐÂY LÀ DÒNG SỬA LỖI QUAN TRỌNG
        )
        
        # Đếm số người dùng duy nhất từ danh sách đã được lọc
        return commenters.values('author').distinct().count()


class JournalEntry(models.Model):
    """
    Mỗi bài đăng trong Nhật ký hành trình của bé.
    """
    profile = models.ForeignKey(PatientProfile, on_delete=models.CASCADE, related_name='journal_entries', verbose_name="Hồ sơ bệnh nhi")
    title = models.CharField(max_length=200, verbose_name="Tiêu đề")
    content = models.TextField(verbose_name="Nội dung cập nhật")
    photo = models.ImageField(upload_to='journal_photos/', blank=True, null=True, verbose_name="Hình ảnh đính kèm")
    created_at = models.DateTimeField(default=timezone.now, verbose_name="Ngày đăng")
    is_milestone = models.BooleanField(default=False, verbose_name="Đánh dấu là Mốc quan trọng")
    
    # Mở rộng để có tương tác
    likes = models.ManyToManyField(User, related_name='liked_entries', blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} - Nhật ký của {self.profile.nickname}"

    def number_of_likes(self):
        return self.likes.count()