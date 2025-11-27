from django import forms
from .models import ForumPost, PostComment, CommunityGroup, CommunityEvent

class ForumPostForm(forms.ModelForm):
    """
    Form tạo bài viết
    """
    class Meta:
        model = ForumPost
        fields = ['topic', 'title', 'content'] # 'group' và 'status' sẽ do View xử lý
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-control', 
                'placeholder': 'Tiêu đề bài viết (ngắn gọn, súc tích)...'
            }),
            'content': forms.Textarea(attrs={
                'class': 'form-control', 
                'rows': 5, 
                'placeholder': 'Chia sẻ câu chuyện hoặc kinh nghiệm của bạn...'
            }),
            'topic': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        super(ForumPostForm, self).__init__(*args, **kwargs)
        # Topic không bắt buộc nếu đăng trong Group, view sẽ kiểm tra logic này
        self.fields['topic'].required = False
        self.fields['topic'].empty_label = "-- Chọn chủ đề (Bỏ qua nếu đăng trong nhóm) --"


class PostCommentForm(forms.ModelForm):
    """
    Form bình luận
    """
    class Meta:
        model = PostComment
        fields = ['content']
        widgets = {
            'content': forms.Textarea(attrs={
                'class': 'form-control', 
                'rows': 2, 
                'placeholder': 'Viết bình luận của bạn...'
            })
        }


class CommunityGroupForm(forms.ModelForm):
    """
    Form tạo Nhóm mới (Đã cập nhật Privacy & Target Audience)
    """
    class Meta:
        model = CommunityGroup
        fields = ['name', 'description', 'location', 'privacy', 'target_audience', 'cover_image']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control', 
                'placeholder': 'Tên nhóm (VD: Nhóm Hà Nội)'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control', 
                'rows': 3, 
                'placeholder': 'Mô tả mục đích hoạt động của nhóm...'
            }),
            'location': forms.TextInput(attrs={
                'class': 'form-control', 
                'placeholder': 'Địa điểm (VD: Hà Nội, TP.HCM)...'
            }),
            'privacy': forms.Select(attrs={'class': 'form-select'}),
            'target_audience': forms.Select(attrs={'class': 'form-select'}),
            'cover_image': forms.FileInput(attrs={'class': 'form-control'}),
        }
        labels = {
            'privacy': 'Quyền riêng tư',
            'target_audience': 'Đối tượng tham gia chính',
        }


class CommunityEventForm(forms.ModelForm):
    """
    Form tạo Sự kiện (Đã cập nhật Target Audience)
    """
    class Meta:
        model = CommunityEvent
        fields = [
            'title', 'description', 'event_type', 'target_audience',
            'start_time', 'end_time', 
            'location', 'speaker', 'max_attendees', 'thumbnail'
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Tên sự kiện'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'event_type': forms.Select(attrs={'class': 'form-select'}),
            'target_audience': forms.Select(attrs={'class': 'form-select'}),
            
            # Sử dụng datetime-local để chọn ngày giờ
            'start_time': forms.DateTimeInput(attrs={'class': 'form-control', 'type': 'datetime-local'}),
            'end_time': forms.DateTimeInput(attrs={'class': 'form-control', 'type': 'datetime-local'}),
            
            'location': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Link họp (Online) hoặc Địa chỉ (Offline)'}),
            'speaker': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Tên diễn giả/Bác sĩ...'}),
            'max_attendees': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'thumbnail': forms.FileInput(attrs={'class': 'form-control'}),
        }
        labels = {
            'target_audience': 'Sự kiện dành cho',
        }