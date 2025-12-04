from django import forms
from .models import KnowledgeArticle, KnowledgeVideo

class KnowledgeArticleForm(forms.ModelForm):
    """
    Form để Chuyên gia đăng bài viết kiến thức mới.
    """
    class Meta:
        model = KnowledgeArticle
        fields = ['title', 'category', 'summary', 'content', 'thumbnail', 'tags']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Tiêu đề bài viết...'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'summary': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Tóm tắt ngắn gọn nội dung...'}),
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 10, 'placeholder': 'Nội dung chi tiết bài viết...'}),
            'thumbnail': forms.FileInput(attrs={'class': 'form-control'}),
            'tags': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'VD: #tim mạch, #phẫu thuật (cách nhau bằng dấu phẩy)'}),
        }
        labels = {
            'title': 'Tiêu đề',
            'category': 'Danh mục',
            'summary': 'Tóm tắt',
            'content': 'Nội dung',
            'thumbnail': 'Ảnh bìa',
            'tags': 'Thẻ (Tags)',
        }

class KnowledgeVideoForm(forms.ModelForm):
    class Meta:
        model = KnowledgeVideo
        fields = ['title', 'category', 'speaker', 'video_url', 'duration', 'thumbnail']
        
        # Cập nhật widgets để thêm class Bootstrap 'form-control'
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nhập tiêu đề video...'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'speaker': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Tên bác sĩ/diễn giả'}),
            'video_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://www.youtube.com/watch?v=...'}),
            'duration': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'VD: 10:30'}),
            'thumbnail': forms.FileInput(attrs={'class': 'form-control'}),
        }