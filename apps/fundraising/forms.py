# apps/fundraising/forms.py
from django import forms
from .models import FundraisingCampaign

# Các lựa chọn cho tình trạng bệnh lý, bạn có thể lấy từ model PatientProfile
CONDITION_CHOICES = [
    ('', '--- Chọn tình trạng bệnh lý ---'),
    ('thong_lien_that', 'Thông liên thất'),
    ('thong_lien_nhi', 'Thông liên nhĩ'),
    ('tu_chung_fallot', 'Tứ chứng Fallot'),
    ('khac', 'Khác'),
]

# class CampaignStep1Form(forms.Form):
#     """Form cho Bước 1: Thông tin chiến dịch"""
#     title = forms.CharField(
#         label='Tiêu đề chiến dịch',
#         widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ví dụ: Phẫu thuật tim cho bé Minh An'})
#     )
#     patient_name = forms.CharField(
#         label='Tên của bé',
#         widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ví dụ: Bé Minh An'})
#     )
#     patient_age = forms.IntegerField(
#         label='Tuổi',
#         widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Ví dụ: 3'})
#     )
#     medical_condition = forms.ChoiceField(
#         label='Tình trạng bệnh lý',
#         choices=CONDITION_CHOICES,
#         widget=forms.Select(attrs={'class': 'form-select'})
#     )
#     goal_amount = forms.DecimalField(
#         label='Số tiền cần gây quỹ (VNĐ)',
#         widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Ví dụ: 500000000'}),
#         help_text="Vui lòng nhập dựa trên dự toán chi phí từ bệnh viện."
#     )
#     description = forms.CharField(
#         label='Mô tả chiến dịch',
#         widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Chia sẻ câu chuyện của bé và lý do cần gây quỹ...'})
#     )

class CampaignStep1Form(forms.Form):
    """Form cho Bước 1: Thông tin cơ bản và Chi tiết chi phí"""
    title = forms.CharField(
        label='Tiêu đề chiến dịch',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ví dụ: Chi phí phẫu thuật tim cho bé Minh An'})
    )
    description = forms.CharField(
        label='Mô tả chiến dịch',
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Chia sẻ câu chuyện về đợt điều trị sắp tới...'})
    )
    
    # Các trường chi phí mới
    cost_surgery = forms.DecimalField(
        label='Chi phí phẫu thuật (VNĐ)',
        initial=0,
        widget=forms.NumberInput(attrs={'class': 'form-control'})
    )
    cost_recovery = forms.DecimalField(
        label='Chi phí hồi sức (VNĐ)',
        initial=0,
        widget=forms.NumberInput(attrs={'class': 'form-control'})
    )
    cost_medicine = forms.DecimalField(
        label='Thuốc men & Vật tư (VNĐ)',
        initial=0,
        widget=forms.NumberInput(attrs={'class': 'form-control'})
    )
    cost_testing = forms.DecimalField(
        label='Khám & Xét nghiệm (VNĐ)',
        initial=0,
        widget=forms.NumberInput(attrs={'class': 'form-control'})
    )

class CampaignStep2Form(forms.Form):
    """Form cho Bước 2: Chi tiết y tế"""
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

class CampaignStep3Form(forms.ModelForm):
    """Form cho Bước 3: Tải lên tài liệu xác thực"""
    class Meta:
        model = FundraisingCampaign
        fields = [
            'diagnosis_document', 
            'cost_estimate_document', 
            'personal_id_document', 
            'child_photo'
        ]
        # Các labels và widgets đã có trong file HTML nên không cần ở đây

    def __init__(self, *args, **kwargs):
        super(CampaignStep3Form, self).__init__(*args, **kwargs)
        self.fields['diagnosis_document'].required = True
        self.fields['cost_estimate_document'].required = True
        self.fields['personal_id_document'].required = True
        self.fields['child_photo'].required = False