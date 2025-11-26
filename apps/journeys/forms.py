# apps/journeys/forms.py
from django import forms
from .models import PatientProfile, JournalEntry

# ==============================================================================
# FORMS CHO LUỒNG TẠO HỒ SƠ HÀNH TRÌNH (MULTI-STEP)
# ==============================================================================

class ProfileStep1Form(forms.ModelForm):
    """Form cho Bước 1: Thông tin cơ bản của bé."""
    class Meta:
        model = PatientProfile
        fields = [
            'nickname', 'date_of_birth', 'profile_image', 'location', 
            'condition_category', 'condition_details', 'story'
        ]
        labels = {
            'nickname': 'Tên hoặc biệt danh của bé',
            'date_of_birth': 'Ngày sinh của bé',
            'profile_image': 'Ảnh đại diện của bé',
            'location': 'Tỉnh/Thành phố',
            'condition_category': 'Tình trạng bệnh lý',
            'condition_details': 'Mô tả chi tiết tình trạng bệnh',
            'story': 'Câu chuyện của bé và gia đình',
        }
        widgets = {
            'nickname': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ví dụ: Bé Minh An'}),
            'date_of_birth': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'location': forms.Select(attrs={'class': 'form-select'}),
            'condition_category': forms.Select(attrs={'class': 'form-select'}),
            'condition_details': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Giải thích rõ hơn nếu chọn "Khác" hoặc cung cấp thêm thông tin về chẩn đoán của bác sĩ.'}),
            'story': forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Chia sẻ về tính cách, sở thích của bé và hoàn cảnh gia đình...'}),
            # Dùng FileInput để tránh hiện text mặc định của Django
            'profile_image': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
        }


class ProfileStep2Form(forms.ModelForm):
    """Form cho Bước 2: Chi tiết điều trị."""
    class Meta:
        model = PatientProfile
        fields = ['hospital_name', 'doctor_name', 'medical_documents']
        labels = {
            'hospital_name': 'Bệnh viện điều trị',
            'doctor_name': 'Bác sĩ điều trị chính (tùy chọn)',
            'medical_documents': 'Tài liệu y tế (kết quả khám, chẩn đoán...)',
        }
        widgets = {
            'hospital_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ví dụ: Bệnh viện Tim Hà Nội'}),
            'doctor_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ví dụ: BS. Nguyễn Văn A'}),
            'medical_documents': forms.FileInput(attrs={'class': 'form-control'}),
        }


class ProfileStep3Form(forms.ModelForm):
    """Form cho Bước 3: Cài đặt riêng tư và hỗ trợ."""
    class Meta:
        model = PatientProfile
        fields = ['privacy_level', 'allow_donations', 'allow_community_support']
        labels = {
            'privacy_level': 'Mức độ hiển thị hồ sơ',
            'allow_donations': 'Cho phép khởi tạo chiến dịch gây quỹ cho bé',
            'allow_community_support': 'Cho phép thành viên cộng đồng gửi lời động viên',
        }
        widgets = {
            'privacy_level': forms.Select(attrs={'class': 'form-select'}),
            'allow_donations': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'allow_community_support': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


# ==============================================================================
# FORM TẠO BÀI ĐĂNG NHẬT KÝ
# ==============================================================================

class JournalEntryForm(forms.ModelForm):
    """Form để gia đình đăng bài cập nhật trong nhật ký hành trình."""
    class Meta:
        model = JournalEntry
        fields = ['title', 'content', 'photo', 'is_milestone']
        labels = {
            'title': 'Tiêu đề bài viết',
            'content': 'Nội dung cập nhật',
            'photo': 'Đính kèm hình ảnh (tùy chọn)',
            'is_milestone': 'Đánh dấu đây là một mốc quan trọng',
        }
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Hôm nay có gì mới?'}),
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Hôm nay bé thế nào? Hãy chia sẻ một khoảnh khắc...'}),
            'photo': forms.FileInput(attrs={'class': 'form-control'}),
            'is_milestone': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

# ==============================================================================
# FORM CẬP NHẬT HỒ SƠ HÀNH TRÌNH
# ==============================================================================

class PatientProfileUpdateForm(forms.ModelForm):
    """
    Form cho phép gia đình cập nhật thông tin hành trình của bé.
    """
    class Meta:
        model = PatientProfile
        fields = [
            'nickname', 'profile_image', 'story', 'hospital_name', 
            'doctor_name', 'treatment_status', 'privacy_level'
        ]
        labels = {
            'nickname': 'Tên hoặc biệt danh của bé',
            'profile_image': 'Thay đổi ảnh đại diện',
            'story': 'Cập nhật câu chuyện của bé',
            'hospital_name': 'Bệnh viện điều trị',
            'doctor_name': 'Bác sĩ điều trị',
            'treatment_status': 'Trạng thái điều trị hiện tại',
            'privacy_level': 'Mức độ hiển thị hành trình',
        }
        widgets = {
            # QUAN TRỌNG: Chỉ dùng FileInput, không dùng ClearableFileInput để tránh lỗi hiển thị
            'profile_image': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
            'nickname': forms.TextInput(attrs={'class': 'form-control'}),
            'story': forms.Textarea(attrs={'class': 'form-control', 'rows': 5}),
            'hospital_name': forms.TextInput(attrs={'class': 'form-control'}),
            'doctor_name': forms.TextInput(attrs={'class': 'form-control'}),
            'treatment_status': forms.Select(attrs={'class': 'form-select'}),
            'privacy_level': forms.Select(attrs={'class': 'form-select'}),
        }