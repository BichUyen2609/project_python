# apps/community/forms.py
from django import forms
from .models import PostComment

class PostCommentForm(forms.ModelForm):
    """
    Form để người dùng gửi bình luận vào một bài đăng nhật ký.
    """
    class Meta:
        model = PostComment
        fields = ['content']
        widgets = {
            'content': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Viết lời động viên của bạn...'
            }),
        }
        labels = {
            'content': '' # Ẩn label mặc định
        }