# apps/fundraising/forms.py
from django import forms
from .models import FundraisingCampaign, Donation, CampaignPostVerification, CampaignExpense

# ==============================================================================
# FORMS CHO LUỒNG TẠO CHIẾN DỊCH (MULTI-STEP)
# ==============================================================================

class CampaignStep1Form(forms.Form):
    """Form cho Bước 1: Thông tin chiến dịch cơ bản."""
    title = forms.CharField(
        label='Tiêu đề chiến dịch',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ví dụ: Chi phí phẫu thuật tim cho bé Minh An'})
    )
    goal_amount = forms.DecimalField(
        label='Số tiền cần gây quỹ (VNĐ)',
        widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Ví dụ: 100000000'}),
        help_text="Vui lòng nhập dựa trên dự toán chi phí từ bệnh viện."
    )
    description = forms.CharField(
        label='Mô tả chiến dịch',
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Chia sẻ câu chuyện về đợt điều trị sắp tới và lý do cần gây quỹ...'})
    )

class CampaignStep2Form(forms.Form):
    """
    Form cho Bước 2: Chi tiết y tế, liên hệ & TÀI KHOẢN NGÂN HÀNG.
    [UPDATE] Đã thêm các trường ngân hàng để nhận giải ngân.
    """
    # --- Phần 1: Y tế & Liên hệ ---
    hospital_name = forms.CharField(
        label='Bệnh viện điều trị',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ví dụ: Bệnh viện Tim Hà Nội'})
    )
    doctor_name = forms.CharField(
        label='Bác sĩ điều trị',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ví dụ: BS. Nguyễn Văn A'})
    )
    treatment_date = forms.DateField(
        label='Ngày phẫu thuật dự kiến',
        required=False,
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})
    )
    contact_phone = forms.CharField(
        label='Số điện thoại liên hệ',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '0901234567'})
    )
    contact_email = forms.EmailField(
        label='Email liên hệ',
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'example@gmail.com'})
    )

    # --- [NEW] Phần 2: Tài khoản nhận tiền (Quan trọng cho Payout) ---
    beneficiary_bank = forms.CharField(
        label='Ngân hàng thụ hưởng',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'VD: Vietcombank, MBBank'}),
        help_text="Ngân hàng của người đại diện gia đình."
    )
    beneficiary_number = forms.CharField(
        label='Số tài khoản',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nhập số tài khoản chính xác'})
    )
    beneficiary_name = forms.CharField(
        label='Tên chủ tài khoản',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'VD: NGUYEN VAN A', 'style': 'text-transform: uppercase;'}),
        help_text="Vui lòng nhập không dấu, in hoa."
    )

class CampaignStep3Form(forms.ModelForm):
    """Form cho Bước 3: Tải lên tài liệu xác thực."""
    diagnosis_document = forms.FileField(
        label='1. Kết quả chẩn đoán', 
        widget=forms.FileInput(attrs={'class': 'form-control'}),
        required=True
    )
    cost_estimate_document = forms.FileField(
        label='2. Dự toán chi phí', 
        widget=forms.FileInput(attrs={'class': 'form-control'}),
        required=True
    )
    personal_id_document = forms.FileField(
        label='3. Giấy tờ tùy thân người đại diện', 
        widget=forms.FileInput(attrs={'class': 'form-control'}),
        required=True
    )
    child_photo = forms.ImageField(
        label='4. Hình ảnh của bé (tùy chọn)', 
        widget=forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
        required=False
    )
    
    class Meta:
        model = FundraisingCampaign
        fields = [
            'diagnosis_document', 
            'cost_estimate_document', 
            'personal_id_document', 
            'child_photo'
        ]

# ==============================================================================
# FORMS QUẢN LÝ CHIẾN DỊCH (UPDATE & UPLOAD CHỨNG TỪ)
# ==============================================================================

class CampaignUpdateForm(forms.ModelForm):
    """Form cho chủ chiến dịch cập nhật thông tin."""
    class Meta:
        model = FundraisingCampaign
        # Cho phép cập nhật cả thông tin ngân hàng nếu nhập sai lúc đầu
        fields = ['title', 'description', 'contact_phone', 'contact_email', 'beneficiary_bank', 'beneficiary_number', 'beneficiary_name'] 
        labels = {
            'title': 'Tiêu đề chiến dịch',
            'description': 'Nội dung câu chuyện',
            'contact_phone': 'Số điện thoại liên hệ',
            'contact_email': 'Email liên hệ',
            'beneficiary_bank': 'Ngân hàng thụ hưởng',
            'beneficiary_number': 'Số tài khoản',
            'beneficiary_name': 'Tên chủ tài khoản',
        }
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 10}),
            'contact_phone': forms.TextInput(attrs={'class': 'form-control'}),
            'contact_email': forms.EmailInput(attrs={'class': 'form-control'}),
            'beneficiary_bank': forms.TextInput(attrs={'class': 'form-control'}),
            'beneficiary_number': forms.TextInput(attrs={'class': 'form-control'}),
            'beneficiary_name': forms.TextInput(attrs={'class': 'form-control', 'style': 'text-transform: uppercase;'}),
        }

# [NEW] Form tải lên bằng chứng chi tiêu (Hóa đơn/Biên lai)
class VerificationDocumentForm(forms.ModelForm):
    """
    Form để gia đình tải lên hóa đơn, chứng từ sau khi đã nhận tiền quyên góp.
    """
    class Meta:
        model = CampaignPostVerification
        fields = ['title', 'description', 'document_file']
        labels = {
            'title': 'Tên loại hóa đơn',
            'description': 'Ghi chú chi tiết',
            'document_file': 'Hình ảnh hóa đơn/Chứng từ',
        }
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'VD: Hóa đơn phẫu thuật ngày 23/11'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Chi tiết về khoản chi này...'}),
            'document_file': forms.FileInput(attrs={'class': 'form-control'}),
        }

# ==============================================================================
# FORMS ỦNG HỘ (DONATE)
# ==============================================================================

class DonationForm(forms.ModelForm):
    class Meta:
        model = Donation
        fields = ['amount', 'donor_name', 'donor_email', 'donor_phone', 'message', 'is_anonymous']
        labels = {
            'amount': 'Số tiền ủng hộ (VNĐ)',
            'donor_name': 'Tên hiển thị',
            'donor_email': 'Email (Để nhận xác nhận)',
            'donor_phone': 'Số điện thoại',
            'message': 'Lời nhắn',
            'is_anonymous': 'Ủng hộ ẩn danh',
        }
        widgets = {
            'amount': forms.NumberInput(attrs={'class': 'form-control fw-bold text-primary', 'placeholder': 'Ví dụ: 200000', 'min': '1000'}),
            'donor_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nhập tên bạn'}),
            'donor_email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'example@gmail.com'}),
            'donor_phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '09... (Tùy chọn)'}),
            'message': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Gửi lời chúc...'}),
            'is_anonymous': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }



class ExpenseRequestForm(forms.ModelForm):
    class Meta:
        model = CampaignExpense
        fields = ['title', 'amount', 'date', 'category', 'proof_documents']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'VD: Chi phí phẫu thuật lần 1'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Nhập số tiền VNĐ'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            # CheckboxSelectMultiple cho phép chọn nhiều chứng từ
            'proof_documents': forms.CheckboxSelectMultiple(),
        }
        labels = {
            'title': 'Tên khoản chi',
            'amount': 'Số tiền cần giải ngân',
            'date': 'Ngày chi tiêu (theo hóa đơn)',
            'category': 'Hạng mục',
            'proof_documents': 'Chọn chứng từ/hóa đơn đính kèm',
        }

    def __init__(self, *args, **kwargs):
        # Lấy tham số campaign truyền từ View vào
        campaign = kwargs.pop('campaign', None)
        super(ExpenseRequestForm, self).__init__(*args, **kwargs)
        
        if campaign:
            # QUAN TRỌNG: Chỉ hiện thị chứng từ thuộc về chiến dịch này
            self.fields['proof_documents'].queryset = CampaignPostVerification.objects.filter(
                campaign=campaign
            ).order_by('-uploaded_at')
            
            # Nếu chưa có chứng từ nào thì thông báo
            if not self.fields['proof_documents'].queryset.exists():
                self.fields['proof_documents'].help_text = "Bạn chưa tải lên chứng từ nào. Vui lòng quay lại trang chi tiết để tải lên trước."