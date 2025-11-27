# apps/fundraising/admin.py
from django.contrib import admin
from django.contrib import messages
from django.utils.html import format_html
from .models import FundraisingCampaign, Donation, CampaignPostVerification, CampaignExpense
from .services import execute_payout_transaction # Import service vừa tạo

# ==============================================================================
# INLINES
# ==============================================================================

class DonationInline(admin.TabularInline):
    model = Donation
    extra = 0
    readonly_fields = ('created_at', 'order_id', 'transaction_id', 'payment_method', 'status')
    fields = ('donor_name', 'amount', 'payment_method', 'status', 'created_at')
    can_delete = False
    ordering = ('-created_at',)

class ExpenseInline(admin.TabularInline):
    model = CampaignExpense
    extra = 0
    fields = ('title', 'amount', 'date', 'category', 'status')
    verbose_name = "Khoản chi tiêu"
    verbose_name_plural = "Quản lý Giải ngân & Chi tiêu"

class VerificationInline(admin.TabularInline):
    model = CampaignPostVerification
    extra = 0
    readonly_fields = ('uploaded_at', 'document_link')
    fields = ('title', 'document_link', 'is_verified_by_admin', 'description')
    
    def document_link(self, obj):
        if obj.document_file:
            return format_html("<a href='{}' target='_blank'>Xem file</a>", obj.document_file.url)
        return "-"
    document_link.short_description = "File chứng từ"

# ==============================================================================
# MAIN ADMIN CLASSES
# ==============================================================================

@admin.register(FundraisingCampaign)
class FundraisingCampaignAdmin(admin.ModelAdmin):
    list_display = ('title', 'get_patient_name', 'goal_amount', 'current_amount', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('title', 'profile__nickname', 'profile__full_name')
    readonly_fields = ('current_amount', 'created_at')
    
    fieldsets = (
        ('Thông tin chung', {
            'fields': ('profile', 'title', 'description', 'status', 'created_at')
        }),
        ('Tài chính & Vận động', {
            'fields': ('goal_amount', 'current_amount', 'end_date')
        }),
        ('Thông tin Y tế & Liên hệ', {
            'fields': ('hospital_name', 'doctor_name', 'treatment_date', 'contact_phone', 'contact_email')
        }),
        # [NEW] Thêm phần này để Admin biết chuyển tiền đi đâu
        ('Tài khoản Thụ hưởng (Gia đình/BV)', {
            'fields': ('beneficiary_bank', 'beneficiary_number', 'beneficiary_name'),
            'classes': ('collapse',), # Mặc định thu gọn cho gọn
        }),
        ('Tài liệu & Hình ảnh', {
            'fields': ('child_photo', 'diagnosis_document', 'cost_estimate_document', 'personal_id_document')
        }),
    )

    inlines = [ExpenseInline, VerificationInline, DonationInline]

    def get_patient_name(self, obj):
        return obj.profile.nickname
    get_patient_name.short_description = 'Bệnh nhi'


@admin.register(Donation)
class DonationAdmin(admin.ModelAdmin):
    list_display = ('donor_name', 'amount', 'campaign', 'payment_method', 'status', 'created_at')
    list_filter = ('status', 'payment_method', 'created_at', 'is_anonymous')
    search_fields = ('donor_name', 'campaign__title', 'order_id')
    readonly_fields = ('order_id', 'transaction_id', 'created_at')


@admin.register(CampaignExpense)
class ExpenseAdmin(admin.ModelAdmin):
    """
    Trang quản lý chi tiêu với quy trình Maker-Checker (2 lớp duyệt).
    """
    list_display = ('title', 'amount', 'campaign', 'status', 'verifier', 'approver', 'date')
    list_filter = ('status', 'category')
    search_fields = ('title', 'campaign__title')
    date_hierarchy = 'date'
    filter_horizontal = ('proof_documents',)
    
    # Các trường chỉ đọc để đảm bảo lịch sử minh bạch
    readonly_fields = ('verifier', 'approver', 'status') 

    fieldsets = (
        ('Chi tiết khoản chi', {
            'fields': ('campaign', 'title', 'amount', 'date', 'category')
        }),
        ('Xác thực & Bằng chứng', {
            'fields': ('proof_documents', 'note', 'status')
        }),
        ('Lịch sử phê duyệt (Audit Log)', {
            'fields': ('verifier', 'approver')
        }),
    )

    # Đăng ký 2 hành động xử lý
    actions = ['action_verify_documents', 'action_execute_payout']

    # --- ACTION 1: KIỂM TRA HÓA ĐƠN (MAKER) ---
    @admin.action(description="1. [MAKER] Xác thực hóa đơn hợp lệ")
    def action_verify_documents(self, request, queryset):
        updated = 0
        for expense in queryset:
            if expense.status == 'pending':
                expense.status = 'verified'
                expense.verifier = request.user # Lưu người kiểm tra
                expense.save()
                updated += 1
        self.message_user(request, f"Đã xác thực {updated} khoản chi. Chuyển sang bước Duyệt chi.", messages.INFO)

    # --- ACTION 2: CHUYỂN TIỀN (CHECKER) ---
    @admin.action(description="2. [CHECKER] Duyệt & Chuyển tiền (Payout)")
    def action_execute_payout(self, request, queryset):
        success_count = 0
        for expense in queryset:
            # Rule 1: Phải Verify trước
            if expense.status != 'verified':
                self.message_user(request, f"Bỏ qua '{expense.title}': Chưa được kiểm tra hóa đơn!", messages.WARNING)
                continue
            
            # Rule 2: Chống gian lận (Người chi != Người kiểm tra)
            if expense.verifier == request.user:
                self.message_user(request, f"CẢNH BÁO: Bạn đã kiểm tra hóa đơn '{expense.title}'. Cần tài khoản Admin khác phê duyệt chuyển tiền!", messages.ERROR)
                continue

            # Gọi Service chuyển tiền
            success, msg = execute_payout_transaction(expense)
            
            if success:
                expense.status = 'approved'
                expense.approver = request.user # Lưu người chuyển tiền
                expense.save()
                success_count += 1
                self.message_user(request, f"OK: '{expense.title}' - {msg}", messages.SUCCESS)
            else:
                self.message_user(request, f"Lỗi Bank: '{expense.title}' - {msg}", messages.ERROR)