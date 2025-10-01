# e:/projectpython/apps/users/forms.py

from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User
from .models import UserProfile

# ==============================================================================
# FORM ĐĂNG KÝ TÀI KHOẢN
# ==============================================================================

class RegistrationForm(forms.Form):
    """
    Form xử lý việc đăng ký tài khoản người dùng mới.
    Sử dụng forms.Form để có sự kiểm soát tường minh đối với từng trường,
    đặc biệt là việc tạo User và UserProfile.
    """
    # Lọc bỏ vai trò 'admin' khỏi danh sách lựa chọn khi đăng ký
    USER_TYPE_CHOICES = [
        choice for choice in UserProfile.USER_TYPE_CHOICES if choice[0] != 'admin'
    ]

    # --- Định nghĩa các trường của form ---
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

    # --- Các phương thức kiểm tra dữ liệu (validation) ---
    def clean_username(self):
        """Kiểm tra username có hợp lệ và đã tồn tại hay chưa."""
        username = self.cleaned_data.get('username').lower()
        if ' ' in username:
            raise forms.ValidationError("Tên đăng nhập không được chứa dấu cách.")
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError("Tên đăng nhập này đã có người sử dụng.")
        return username

    def clean_email(self):
        """Kiểm tra email đã tồn tại hay chưa."""
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("Email này đã được sử dụng để đăng ký tài khoản.")
        return email

    def clean(self):
        """Kiểm tra mật khẩu xác nhận có khớp không."""
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        password_confirm = cleaned_data.get("password_confirm")

        if password and password_confirm and password != password_confirm:
            # Gắn lỗi vào trường password_confirm để hiển thị thông báo
            self.add_error('password_confirm', "Mật khẩu xác nhận không khớp.")
        
        return cleaned_data

    # --- Phương thức lưu dữ liệu ---
    def save(self, commit=True):
        """
        Tạo đối tượng User và UserProfile từ dữ liệu đã được xác thực của form.
        """
        # Tạo user mới nhưng chưa lưu vào DB
        user = User(
            username=self.cleaned_data['username'],
            email=self.cleaned_data['email']
        )
        user.set_password(self.cleaned_data['password'])

        # Xử lý tách họ và tên
        full_name = self.cleaned_data.get('full_name').strip()
        parts = full_name.rsplit(' ', 1)
        user.first_name = parts[0]
        user.last_name = parts[1] if len(parts) == 2 else ''
        
        if commit:
            user.save()  # Lưu user vào DB, lúc này signal sẽ tự động tạo UserProfile
            user.profile.user_type = self.cleaned_data.get('user_type')
            user.profile.save() # Cập nhật và lưu lại profile

        return user


# ==============================================================================
# FORM ĐĂNG NHẬP
# ==============================================================================

class LoginForm(AuthenticationForm):
    """
    Form đăng nhập, kế thừa từ form mặc định của Django và tùy chỉnh lại widget.
    Sử dụng Tên đăng nhập (username) để xác thực.
    """
    username = forms.CharField(
        label="Tên đăng nhập",
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Nhập tên đăng nhập của bạn',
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