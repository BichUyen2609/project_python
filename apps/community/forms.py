from django import forms
from .models import ForumPost, PostComment

class ForumPostForm(forms.ModelForm):
    class Meta:
        model = ForumPost
        fields = ['topic', 'title', 'content']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Tiêu đề bài viết...'}),
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Nội dung chi tiết...'}),
            'topic': forms.Select(attrs={'class': 'form-select'}),
        }

class PostCommentForm(forms.ModelForm):
    class Meta:
        model = PostComment
        fields = ['content']
        widgets = {
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Viết bình luận...'})
        }