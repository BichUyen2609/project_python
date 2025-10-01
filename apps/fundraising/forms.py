# apps/fundraising/forms.py
from django import forms
from .models import FundraisingCampaign

class FundraisingCampaignForm(forms.ModelForm):
    """
    Form cho phép gia đình tạo một chiến dịch gây quỹ mới.
    """
    class Meta:
        model = FundraisingCampaign
        fields = [
            'title', 'goal_amount', 'end_date', 
            'description', 'hospital_document'
        ]
        labels = {
            'title': 'Tên chiến dịch',
            'goal_amount': 'Số tiền mục tiêu (VNĐ)',
            'end_date': 'Ngày kết thúc dự kiến',
            'description': 'Mô tả chi tiết về chiến dịch và chi phí',
            'hospital_document': 'Tài liệu xác nhận từ bệnh viện (báo giá, chỉ định mổ...)'
        }
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ví dụ: Chi phí phẫu thuật tim cho bé Minh An'}),
            'goal_amount': forms.NumberInput(attrs={'class': 'form-control'}),
            'end_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Giải thích về tình trạng của bé và các khoản chi phí dự kiến...'}),
            'hospital_document': forms.ClearableFileInput(attrs={'class': 'form-control'}),
        }
        help_texts = {
            'goal_amount': 'Vui lòng chỉ nhập số, không nhập ký tự đặc biệt hay chữ.',
            'hospital_document': 'Tài liệu này sẽ giúp tăng tính minh bạch và uy tín cho chiến dịch của bạn.'
        }