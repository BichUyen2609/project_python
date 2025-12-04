# apps/manager/forms.py

from django import forms
from django.utils import timezone
from django.core.exceptions import ValidationError

# --- IMPORT MODELS ---
from apps.community.models import ForumTopic, CommunityEvent, CommunityGroup
from apps.knowledge.models import KnowledgeArticle, KnowledgeCategory, KnowledgeVideo
from apps.users.models import UserProfile
from apps.fundraising.models import (
    FundraisingCampaign, 
    CampaignExpense, 
    Donation, 
    CampaignPostVerification 
)

# --- BASE FORM ---
class BootstrapForm(forms.ModelForm):
    """Form cơ bản tự động thêm class CSS của Bootstrap 5"""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            # Lấy tên loại widget (VD: TextInput, CheckboxInput, Select...)
            widget_type = field.widget.__class__.__name__

            if widget_type == 'CheckboxInput':
                # Checkbox cần class riêng
                field.widget.attrs.update({'class': 'form-check-input'})
            
            elif widget_type == 'Select' or widget_type == 'SelectMultiple':
                # Select box cần class form-select
                # Chỉ update nếu chưa có class (để tránh ghi đè các widget custom)
                if 'class' not in field.widget.attrs:
                    field.widget.attrs.update({'class': 'form-select'})
            
            elif widget_type == 'FileInput' or widget_type == 'ClearableFileInput':
                # File input
                field.widget.attrs.update({'class': 'form-control'})
                
            else:
                # Các loại input còn lại (Text, Number, Date...)
                field.widget.attrs.update({'class': 'form-control'})

# ==============================================================================
# 1. COMMUNITY FORMS
# ==============================================================================

class TopicForm(BootstrapForm):
    class Meta:
        model = ForumTopic
        fields = ['name', 'description', 'icon_class', 'color']
        
        widgets = {
            'color': forms.TextInput(attrs={'type': 'color', 'style': 'height: 40px; width: 60px; padding: 2px;', 'title': 'Chọn màu chủ đạo'}),
            'description': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Mô tả ngắn về chủ đề...'}),
            'icon_class': forms.TextInput(attrs={'placeholder': 'Ví dụ: fas fa-comments'}),
        }

class EventForm(BootstrapForm):
    class Meta:
        model = CommunityEvent
        fields = [
            'title', 'description', 'event_type', 
            'target_audience', 'start_time', 'end_time', 
            'location', 'speaker', 'max_attendees', 
            'organizer', 'thumbnail'
        ]
        
        widgets = {
            'start_time': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
            'end_time': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
            'description': forms.Textarea(attrs={'rows': 4}),
            'event_type': forms.Select(attrs={'class': 'form-select'}),
            'target_audience': forms.Select(attrs={'class': 'form-select'}),
        }
        
        help_texts = {
            'location': 'Địa điểm (Offline) hoặc Link họp (Online).',
            'max_attendees': 'Nhập 0 nếu không giới hạn.',
            'organizer': 'Người chịu trách nhiệm chính.',
        }

class GroupForm(BootstrapForm):
    class Meta:
        model = CommunityGroup
        fields = [
            'name', 'description', 'location', 'cover_image', 
            'privacy', 'is_official', 'target_audience', 'created_by'
        ]
        
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
            'privacy': forms.Select(attrs={'class': 'form-select'}),
            'target_audience': forms.Select(attrs={'class': 'form-select'}),
        }
        
        help_texts = {
            'cover_image': 'Ảnh bìa hiển thị trên trang chủ nhóm.',
            'is_official': 'Tick chọn nếu đây là nhóm chính thức của tổ chức.',
        }

# ==============================================================================
# 2. KNOWLEDGE FORMS
# ==============================================================================

class ArticleForm(BootstrapForm):
    class Meta:
        model = KnowledgeArticle
        fields = ['title', 'category', 'thumbnail', 'summary', 'content', 'tags', 'status', 'is_featured']
        
        widgets = {
            'summary': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Tóm tắt nội dung hiển thị trên thẻ bài viết...'}),
            'tags': forms.TextInput(attrs={'placeholder': 'VD: #suckhoe, #dinhduong (cách nhau bằng dấu phẩy)'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            # Nếu dùng CKEditor cho content, widget sẽ tự động được xử lý bởi thư viện đó
        }
        
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Custom label hoặc help_text nếu cần
        self.fields['thumbnail'].widget.attrs.update({'accept': 'image/*'})

class CategoryForm(BootstrapForm):
    class Meta:
        model = KnowledgeCategory
        fields = ['name', 'slug', 'description', 'icon_class', 'color', 'order']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Mô tả ngắn về danh mục này...'}),
            'color': forms.TextInput(attrs={'type': 'color', 'class': 'form-control form-control-color', 'title': 'Chọn màu'}),
            'icon_class': forms.TextInput(attrs={'placeholder': 'VD: fas fa-book-medical'}),
            'slug': forms.TextInput(attrs={'placeholder': 'Để trống để tự tạo'}),
        }

class VideoForm(BootstrapForm):
    class Meta:
        model = KnowledgeVideo
        fields = ['title', 'category', 'speaker', 'video_url', 'duration', 'thumbnail']
        
        widgets = {
            'category': forms.Select(attrs={'class': 'form-select'}),
            'video_url': forms.URLInput(attrs={'placeholder': 'https://www.youtube.com/watch?v=...'}),
            'duration': forms.TextInput(attrs={'placeholder': 'VD: 10:30'}),
            'speaker': forms.TextInput(attrs={'placeholder': 'VD: BS. Nguyễn Văn A'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Giúp hiển thị đẹp hơn
        self.fields['thumbnail'].widget.attrs.update({'accept': 'image/*'})

# ==============================================================================
# 3. FUNDRAISING FORMS
# ==============================================================================

class CampaignFilterForm(forms.Form):
    search = forms.CharField(required=False, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Tìm tên bé, tiêu đề...'}))
    status = forms.ChoiceField(choices=[('', '--- Tất cả ---')] + list(FundraisingCampaign.STATUS_CHOICES), required=False, widget=forms.Select(attrs={'class': 'form-select'}))
    date_from = forms.DateField(required=False, widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}))
    date_to = forms.DateField(required=False, widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}))

class CampaignSettingsForm(BootstrapForm):
    """
    Form quản lý chiến dịch dành cho Admin
    """
    admin_note = forms.CharField(
        required=False, 
        widget=forms.Textarea(attrs={'rows': 2, 'placeholder': 'Ghi chú lý do thay đổi...'}),
        label="Ghi chú quản trị viên"
    )

    class Meta:
        model = FundraisingCampaign
        fields = [
            'status', 'end_date', 'goal_amount', 
            'beneficiary_bank', 'beneficiary_number', 'beneficiary_name'
        ]
        widgets = {
            'end_date': forms.DateInput(attrs={'type': 'date'}),
            'beneficiary_bank': forms.TextInput(attrs={'placeholder': 'VD: Vietcombank'}),
            'goal_amount': forms.NumberInput(attrs={'min': 0, 'step': 100000}),
            'status': forms.Select(attrs={'class': 'form-select fw-bold'}),
        }
        help_texts = {
            'goal_amount': 'Chỉ thay đổi khi có biến động chi phí điều trị.',
            'status': 'Cẩn trọng khi chuyển sang "Hoàn thành" hoặc "Đóng".'
        }

    def clean_end_date(self):
        end_date = self.cleaned_data.get('end_date')
        if end_date and end_date < timezone.now().date():
            status = self.cleaned_data.get('status')
            if status not in ['closed', 'completed', 'rejected']:
                raise ValidationError("Ngày kết thúc không thể ở quá khứ trừ khi đã đóng chiến dịch.")
        return end_date

    def clean_status(self):
        status = self.cleaned_data.get('status')
        if status == 'draft' and self.instance.current_amount > 0:
            raise ValidationError("Không thể chuyển về 'Bản nháp' khi đã có tiền quyên góp.")
        return status
    
class ExpenseForm(BootstrapForm):
    """
    Form tạo/sửa khoản chi tiêu (Payout Request).
    """
    # Upload file chứng từ nhanh
    evidence_file = forms.FileField(
        required=False, 
        label="Tải lên hóa đơn/chứng từ",
        help_text="Upload ảnh chụp hóa đơn (nếu chưa có trong thư viện).",
        widget=forms.ClearableFileInput(attrs={'accept': 'image/*,application/pdf'})
    )

    class Meta:
        model = CampaignExpense
        fields = ['title', 'amount', 'category', 'date', 'note']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}),
            'note': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Chi tiết nội dung chi tiêu...'}),
            'amount': forms.NumberInput(attrs={'min': 1000, 'step': 1000}),
            'category': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        self.campaign = kwargs.pop('campaign_context', None) 
        super().__init__(*args, **kwargs)
        
        if self.instance.pk and hasattr(self.instance, 'campaign'):
            self.campaign = self.instance.campaign

    def clean_amount(self):
        amount = self.cleaned_data.get('amount')
        if amount is None or amount <= 0:
            raise ValidationError("Số tiền chi phải lớn hơn 0.")

        if self.campaign:
            current_balance = self.campaign.remaining_balance
            # Nếu edit, cộng lại số tiền cũ để tính đúng số dư khả dụng
            if self.instance.pk:
                current_balance += self.instance.amount
            
            if amount > current_balance:
                raise ValidationError(f"Số dư không đủ! Khả dụng: {current_balance:,.0f} VNĐ.")
        
        return amount

    def save(self, commit=True):
        expense = super().save(commit=False)
        
        # Gán campaign và status mặc định nếu tạo mới
        if not expense.pk and self.campaign:
            expense.campaign = self.campaign
            expense.status = 'pending' 
        
        if commit:
            expense.save()
            
            # Xử lý file upload -> tạo CampaignPostVerification
            evidence_file = self.cleaned_data.get('evidence_file')
            if evidence_file:
                verification = CampaignPostVerification.objects.create(
                    campaign=expense.campaign,
                    title=f"Chứng từ chi tiêu: {expense.title}",
                    description="Được upload tự động khi tạo khoản chi.",
                    document_file=evidence_file,
                    is_verified_by_admin=False
                )
                expense.proof_documents.add(verification)
                
        return expense

# ==============================================================================
# 4. USER FORMS
# ==============================================================================

class UserRoleForm(BootstrapForm):
    class Meta:
        model = UserProfile
        fields = ['user_type', 'verification_status', 'phone_number']
        widgets = {
            'user_type': forms.Select(attrs={'class': 'form-select'}),
            'verification_status': forms.Select(attrs={'class': 'form-select'}),
        }