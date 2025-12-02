# e:/projectpython/apps/users/forms.py

from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User
from .models import UserProfile

# ==============================================================================
# 1. FORM ĐĂNG KÝ TÀI KHOẢN
# ==============================================================================

class RegistrationForm(forms.Form):
    """
    Form xử lý việc đăng ký tài khoản người dùng mới.
    Sử dụng forms.Form để kiểm soát chi tiết từng trường.
    """
    # Lọc bỏ vai trò 'admin' khỏi danh sách lựa chọn khi đăng ký
    USER_TYPE_CHOICES = [
        choice for choice in UserProfile.USER_TYPE_CHOICES if choice[0] != 'admin'
    ]

    full_name = forms.CharField(
        label="Họ và tên",
        max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nguyễn Văn A'})
    )
    username = forms.CharField(
        label="Tên đăng nhập",
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'nguyenvana'}),
        help_text="Viết liền không dấu, không chứa ký tự đặc biệt."
    )
    email = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'your@email.com'})
    )
    user_type = forms.ChoiceField(
        label="Vai trò của bạn",
        choices=[('', '--- Chọn vai trò ---')] + USER_TYPE_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    password = forms.CharField(
        label="Mật khẩu",
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': '••••••••'})
    )
    password_confirm = forms.CharField(
        label="Xác nhận mật khẩu",
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': '••••••••'})
    )
    agree_terms = forms.BooleanField(
        label="Tôi đồng ý với Điều khoản sử dụng và Chính sách bảo mật",
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        error_messages={'required': 'Bạn phải đồng ý với các điều khoản để tiếp tục.'}
    )

    def clean_username(self):
        username = self.cleaned_data.get('username').lower()
        if ' ' in username:
            raise forms.ValidationError("Tên đăng nhập không được chứa dấu cách.")
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError("Tên đăng nhập này đã có người sử dụng.")
        return username

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("Email này đã được sử dụng để đăng ký tài khoản.")
        return email

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        password_confirm = cleaned_data.get("password_confirm")

        if password and password_confirm and password != password_confirm:
            self.add_error('password_confirm', "Mật khẩu xác nhận không khớp.")
        
        return cleaned_data

    def save(self, commit=True):
        user = User(
            username=self.cleaned_data['username'],
            email=self.cleaned_data['email']
        )
        user.set_password(self.cleaned_data['password'])

        full_name = self.cleaned_data.get('full_name', '').strip()
        if full_name:
            parts = full_name.rsplit(' ', 1)
            user.first_name = parts[0]
            user.last_name = parts[1] if len(parts) == 2 else ''
        
        if commit:
            user.save()
            # Cập nhật UserProfile (được tạo tự động bởi signal)
            if hasattr(user, 'profile'):
                user.profile.user_type = self.cleaned_data.get('user_type')
                user.profile.save()

        return user


# ==============================================================================
# 2. FORM ĐĂNG NHẬP
# ==============================================================================

class LoginForm(AuthenticationForm):
    """
    Form đăng nhập, kế thừa từ AuthenticationForm của Django.
    """
    username = forms.CharField(
        label="Tên đăng nhập",
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Nhập tên đăng nhập',
            'autofocus': True
        })
    )
    password = forms.CharField(
        label="Mật khẩu",
        strip=False,
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': '••••••••',
            'autocomplete': 'current-password'
        }),
    )


# ==============================================================================
# 3. FORM XÁC MINH CHUYÊN GIA (Đã sửa lỗi thụt lề)
# ==============================================================================

class ExpertVerificationForm(forms.ModelForm):
    """
    Form để chuyên gia/bác sĩ cập nhật thông tin xác minh
    """
    # [QUAN TRỌNG] class Meta phải thụt vào trong class ExpertVerificationForm
    class Meta:
        model = UserProfile
        fields = ['specialization', 'workplace', 'verification_document']
        widgets = {
            'specialization': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'VD: Chuyên khoa Tim mạch, Nhi khoa...'}),
            'workplace': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'VD: Bệnh viện Nhi Đồng 1'}),
            'verification_document': forms.FileInput(attrs={'class': 'form-control'}),
        }
        help_texts = {
            'verification_document': 'Vui lòng tải lên ảnh chụp bằng cấp, chứng chỉ hành nghề hoặc thẻ nhân viên.'
        }


# ==============================================================================
# 4. FORM CÀI ĐẶT TÀI KHOẢN
# ==============================================================================

class UserUpdateForm(forms.ModelForm):
    """Form cập nhật thông tin cơ bản của User (Họ tên, Email)"""
    email = forms.EmailField(widget=forms.TextInput(attrs={'class': 'form-control', 'readonly': 'readonly'}))

    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
        }

class ProfileUpdateForm(forms.ModelForm):
    """Form cập nhật thông tin trong Profile (Avatar, SĐT)"""
    class Meta:
        model = UserProfile
        fields = ['avatar', 'phone_number']
        widgets = {
            'phone_number': forms.TextInput(attrs={'class': 'form-control'}),
            'avatar': forms.FileInput(attrs={'class': 'form-control'}),
        }
