# apps/journeys/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.core.files.uploadedfile import InMemoryUploadedFile
from django.urls import reverse
from django.http import HttpResponseForbidden
import base64
import io
from datetime import date

# Import Forms
from apps.community.forms import PostCommentForm
from .forms import (
    JournalEntryForm,
    ProfileStep1Form,
    ProfileStep2Form,
    ProfileStep3Form,
    PatientProfileUpdateForm
)

# Import Models
from apps.journeys.models import JournalEntry, PatientProfile
from apps.notifications.models import Notification
from apps.community.models import PostComment
from django.views.generic import ListView

# ==============================================================================
# SECTION 1: CÁC VIEW HIỂN THỊ & TƯƠNG TÁC (PUBLIC & LOGGED IN)
# ==============================================================================

class JourneyListView(ListView):
    """
    Hiển thị danh sách hành trình:
    - Hỗ trợ phân trang (Pagination)
    - Hỗ trợ lọc (Filter): Tất cả, Nổi bật, Đang điều trị
    - Tối ưu truy vấn (Prefetching)
    """
    model = PatientProfile
    template_name = 'journeys/journey_list.html'
    context_object_name = 'journeys'
    paginate_by = 9  # Số lượng hành trình trên 1 trang

    def get_queryset(self):
        # 1. Base Query: Chỉ lấy hồ sơ công khai và đã được admin duyệt
        qs = PatientProfile.objects.filter(
            is_verified_by_admin=True,
            privacy_level='public'
        )

        # 2. Tối ưu hóa truy vấn (Tránh lỗi N+1 query)
        # - select_related: cho khóa ngoại (family_user)
        # - prefetch_related: cho quan hệ nhiều-nhiều hoặc ngược chiều (campaigns, journal_entries, followers)
        qs = qs.select_related('family_user').prefetch_related(
            'campaigns', 
            'journal_entries',
            'followers'
        )

        # 3. Xử lý Lọc (Filter) từ URL (GET param)
        # Ví dụ: ?filter=featured hoặc ?filter=treating
        filter_type = self.request.GET.get('filter')

        if filter_type == 'featured':
            qs = qs.filter(is_featured=True)
        elif filter_type == 'treating':
            qs = qs.filter(treatment_status='treating')

        # 4. Sắp xếp mặc định: Mới nhất lên đầu
        return qs.order_by('-created_at')

    def get_context_data(self, **kwargs):
        # Hàm này dùng để truyền thêm dữ liệu vào template nếu cần
        context = super().get_context_data(**kwargs)
        # Truyền biến filter hiện tại để highlight nút bấm active ở template
        context['current_filter'] = self.request.GET.get('filter', '')
        return context


def journey_detail_view(request, pk):
    """
    Trang chi tiết hành trình.
    - Khách: Xem nội dung.
    - User đã đăng nhập: Like, Comment, Reply, Follow.
    - Chủ nhà (Family): Đăng bài, Xóa comment, Quản lý.
    """
    profile = get_object_or_404(
        PatientProfile.objects.prefetch_related(
            'journal_entries__likes',
            'journal_entries__comments__author__profile',
            'journal_entries__comments__replies__author__profile'
        ), 
        pk=pk
    )

    is_following = False
    if request.user.is_authenticated:
        is_following = profile.followers.filter(id=request.user.id).exists()

    comment_form = PostCommentForm()
    journal_form = JournalEntryForm()

    # --- XỬ LÝ POST REQUEST (CHỈ KHI ĐÃ ĐĂNG NHẬP) ---
    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect(f'/users/login/?next={request.path}')

        # 1. XỬ LÝ BÌNH LUẬN (COMMENT/REPLY)
        if 'submit_comment' in request.POST:
            form_data = PostCommentForm(request.POST)
            if form_data.is_valid():
                journal_entry_id = request.POST.get('journal_entry_id')
                parent_id = request.POST.get('parent_id')
                
                # Link chuẩn để quay lại trang này
                journey_link = reverse('journeys:journey_detail', kwargs={'pk': profile.pk})

                try:
                    journal_entry = profile.journal_entries.get(pk=journal_entry_id)
                    new_comment = form_data.save(commit=False)
                    new_comment.journal_entry = journal_entry
                    new_comment.author = request.user
                    
                    # Xử lý Reply (Trả lời bình luận)
                    parent_comment = None
                    if parent_id:
                        parent_comment = PostComment.objects.filter(id=parent_id).first()
                        if parent_comment:
                            new_comment.parent = parent_comment
                    
                    new_comment.save()

                    # LOGIC THÔNG BÁO:
                    # A. Báo cho chủ hành trình (nếu người cmt KHÔNG PHẢI LÀ CHỦ)
                    if profile.family_user != request.user:
                        Notification.objects.create(
                            sender=request.user,
                            recipient=profile.family_user,
                            title="Bình luận mới",
                            message=f"{request.user.last_name or request.user.username} đã bình luận hành trình của bé {profile.nickname}.",
                            link=journey_link,
                            notification_type='comment'
                        )
                    
                    # B. Báo cho người được Reply (nếu có và KHÁC người đang cmt)
                    if parent_comment and parent_comment.author != request.user and parent_comment.author != profile.family_user:
                         Notification.objects.create(
                            sender=request.user,
                            recipient=parent_comment.author,
                            title="Phản hồi mới",
                            message=f"{request.user.last_name or request.user.username} đã trả lời bình luận của bạn.",
                            link=journey_link,
                            notification_type='comment'
                        )

                    messages.success(request, 'Đã gửi bình luận.')
                except JournalEntry.DoesNotExist:
                    messages.error(request, 'Bài viết không tồn tại.')
            return redirect('journeys:journey_detail', pk=pk)

        # 2. XỬ LÝ ĐĂNG BÀI VIẾT (CHỈ CHỦ NHÀ MỚI ĐƯỢC ĐĂNG)
        elif 'submit_journal_entry' in request.POST:
            if request.user != profile.family_user:
                messages.error(request, "Bạn không có quyền đăng bài ở đây.")
                return redirect('journeys:journey_detail', pk=pk)

            journal_form = JournalEntryForm(request.POST, request.FILES)
            if journal_form.is_valid():
                entry = journal_form.save(commit=False)
                entry.profile = profile
                entry.save()
                
                journey_link = reverse('journeys:journey_detail', kwargs={'pk': profile.pk})
                
                # Gửi thông báo cho Followers
                followers = profile.followers.all()
                for follower in followers:
                    if follower != request.user: 
                        Notification.objects.create(
                            sender=request.user,
                            recipient=follower,
                            title=f"Cập nhật từ {profile.nickname}",
                            message=f"Gia đình vừa đăng nhật ký mới: {entry.title}",
                            link=journey_link,
                            notification_type='system'
                        )
                messages.success(request, 'Đã đăng nhật ký thành công!')
            else:
                messages.error(request, 'Lỗi đăng bài. Vui lòng kiểm tra lại.')
            return redirect('journeys:journey_detail', pk=pk)

        # 3. XỬ LÝ THẢ TIM (LIKE)
        elif 'like_post' in request.POST:
            journal_entry_id = request.POST.get('journal_entry_id')
            try:
                entry = profile.journal_entries.get(pk=journal_entry_id)
                if request.user in entry.likes.all():
                    entry.likes.remove(request.user)
                else:
                    entry.likes.add(request.user)
            except JournalEntry.DoesNotExist:
                pass
            return redirect('journeys:journey_detail', pk=pk)

    context = {
        'profile': profile,
        'comment_form': comment_form,
        'journal_form': journal_form,
        'is_following': is_following,
    }
    return render(request, 'journeys/journey_detail.html', context)


# ==============================================================================
# SECTION 2: CÁC TÍNH NĂNG TƯƠNG TÁC (FOLLOW, CRUD) - [MỚI]
# ==============================================================================

@login_required
def toggle_follow_journey(request, pk):
    """Theo dõi / Bỏ theo dõi hành trình"""
    profile = get_object_or_404(PatientProfile, pk=pk)
    
    # Không cho tự follow chính mình
    if request.user == profile.family_user:
        messages.warning(request, "Bạn là chủ hành trình này rồi ^^")
        return redirect('journeys:journey_detail', pk=pk)

    if profile.followers.filter(id=request.user.id).exists():
        profile.followers.remove(request.user)
        messages.info(request, f"Đã hủy theo dõi bé {profile.nickname}.")
    else:
        profile.followers.add(request.user)
        messages.success(request, f"Đã theo dõi! Bạn sẽ nhận được thông báo khi có bài mới.")
        
        # Báo cho chủ nhà
        profile_link = reverse('users:profile', kwargs={'pk': request.user.pk})
        Notification.objects.create(
            sender=request.user,
            recipient=profile.family_user,
            title="Người quan tâm mới",
            message=f"{request.user.username} đã bắt đầu theo dõi hành trình của bé.",
            link=profile_link, 
            notification_type='follow'
        )

    return redirect('journeys:journey_detail', pk=pk)


@login_required
def delete_journal_entry(request, pk):
    """Xóa bài đăng (Chỉ chủ nhà mới được xóa)"""
    entry = get_object_or_404(JournalEntry, pk=pk)
    profile = entry.profile
    
    if request.user != profile.family_user:
        messages.error(request, "Bạn không có quyền xóa bài này.")
        return redirect('journeys:journey_detail', pk=profile.pk)
    
    entry.delete()
    messages.success(request, "Đã xóa bài viết nhật ký.")
    return redirect('journeys:journey_detail', pk=profile.pk)


@login_required
@login_required
def edit_journal_entry(request, pk):
    """Sửa bài đăng (Chỉ chủ nhà mới được sửa)"""
    entry = get_object_or_404(JournalEntry, pk=pk)
    profile = entry.profile
    
    # Kiểm tra quyền: Chỉ chủ sở hữu mới được sửa
    if request.user != profile.family_user:
        messages.error(request, "Bạn không có quyền sửa bài này.")
        return redirect('journeys:journey_detail', pk=profile.pk)

    if request.method == 'POST':
        form = JournalEntryForm(request.POST, request.FILES, instance=entry)
        if form.is_valid():
            form.save()
            messages.success(request, "Đã cập nhật bài viết thành công.")
            return redirect('journeys:journey_detail', pk=profile.pk)
    else:
        form = JournalEntryForm(instance=entry)
    
    # Render ra template chỉnh sửa riêng biệt
    context = {
        'form': form,
        'entry': entry, # Truyền entry để lấy ảnh cũ hiển thị
        'profile': profile
    }
    return render(request, 'journeys/journal_entry_edit.html', context)

@login_required
def edit_comment(request, pk):
    """[CRUD] Sửa bình luận trực tiếp (Inline Edit)"""
    if request.method != 'POST':
        return redirect('core:home') # Không cho phép GET trực tiếp

    comment = get_object_or_404(PostComment, pk=pk)
    
    # Check quyền
    if request.user != comment.author:
        messages.error(request, "Bạn không có quyền sửa bình luận này.")
    else:
        new_content = request.POST.get('content')
        if new_content:
            comment.content = new_content
            comment.save()
            messages.success(request, "Đã cập nhật bình luận.")
    
    # Redirect về đúng chỗ cũ
    if comment.journal_entry:
        return redirect('journeys:journey_detail', pk=comment.journal_entry.profile.pk)
    elif comment.post:
        return redirect('community:post_detail', slug=comment.post.slug)
    return redirect('/')


@login_required
def delete_comment(request, pk):
    """Xóa bình luận (Chính chủ comment hoặc Chủ hành trình đều được xóa)"""
    comment = get_object_or_404(PostComment, pk=pk)
    # Lấy profile từ journal_entry (vì PostComment liên kết với journal_entry trong app journeys)
    # Lưu ý: PostComment của bạn có thể liên kết với ForumPost hoặc JournalEntry
    # Cần check xem nó thuộc về cái nào
    
    redirect_url = '/'
    
    if comment.journal_entry:
        profile = comment.journal_entry.profile
        redirect_url = reverse('journeys:journey_detail', kwargs={'pk': profile.pk})
        is_owner = profile.family_user == request.user
    else:
        # Nếu là comment của ForumPost thì redirect về bài viết đó
        redirect_url = reverse('community:post_detail', kwargs={'slug': comment.post.slug})
        is_owner = False # Logic xóa cmt diễn đàn có thể khác

    is_author = comment.author == request.user
    
    if is_author or is_owner:
        comment.delete()
        messages.success(request, "Đã xóa bình luận.")
    else:
        messages.error(request, "Bạn không có quyền xóa bình luận này.")
        
    return redirect(redirect_url)


# ==============================================================================
# SECTION 3: WIZARD TẠO HỒ SƠ (GIỮ NGUYÊN NHƯ CŨ)
# ==============================================================================

@login_required
def journey_update_view(request, pk):
    profile = get_object_or_404(PatientProfile, pk=pk)
    if request.user != profile.family_user:
        messages.error(request, "Bạn không có quyền chỉnh sửa hành trình này.")
        return redirect('journeys:journey_detail', pk=pk)

    if request.method == 'POST':
        form = PatientProfileUpdateForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Đã cập nhật thông tin hành trình thành công!")
            return redirect('journeys:journey_detail', pk=pk)
    else: 
        form = PatientProfileUpdateForm(instance=profile)

    context = {'form': form, 'profile': profile}
    return render(request, 'journeys/journey_update_form.html', context)

@login_required
def pending_approval_view(request):
    return render(request, 'journeys/pending_approval.html')

def handle_file_upload_to_session(request, session_key, field_name):
    file = request.FILES.get(field_name)
    if file:
        encoded_content = base64.b64encode(file.read()).decode('utf-8')
        request.session[session_key] = {
            'name': file.name,
            'content': encoded_content,
            'content_type': file.content_type,
        }
    elif session_key not in request.session:
        request.session[session_key] = None

def get_file_from_session(session_data):
    if not session_data:
        return None
    content = base64.b64decode(session_data['content'])
    file = io.BytesIO(content)
    return InMemoryUploadedFile(
        file, None, session_data['name'], session_data['content_type'], len(content), None
    )

@login_required
def create_profile_step1(request):
    if request.method == 'POST':
        form = ProfileStep1Form(request.POST, request.FILES)
        if form.is_valid():
            cleaned_data = form.cleaned_data
            dob = cleaned_data.get('date_of_birth')
            if isinstance(dob, date):
                cleaned_data['date_of_birth'] = dob.isoformat()
            
            cleaned_data.pop('profile_image', None)
            request.session['step1_data'] = cleaned_data
            handle_file_upload_to_session(request, 'step1_image_data', 'profile_image')
            
            if isinstance(request.session['step1_data'].get('date_of_birth'), date):
                request.session['step1_data']['date_of_birth'] = request.session['step1_data']['date_of_birth'].isoformat()
            
            return redirect('journeys:create_profile_step2') 
    else:
        step1_data = request.session.get('step1_data', {})
        form = ProfileStep1Form(initial=step1_data)
        existing_image_data = request.session.get('step1_image_data')

    return render(request, 'journeys/create_patient_step1.html', {
        'form': form,
        'existing_image': existing_image_data
    })

@login_required
def create_profile_step2(request):
    if request.method == 'POST':
        form = ProfileStep2Form(request.POST, request.FILES)
        if form.is_valid():
            cleaned_data = form.cleaned_data
            cleaned_data.pop('medical_documents', None)
            request.session['step2_data'] = cleaned_data
            handle_file_upload_to_session(request, 'step2_document_data', 'medical_documents')
            return redirect('journeys:create_profile_step3') 
    else:
        step2_data = request.session.get('step2_data', {})
        form = ProfileStep2Form(initial=step2_data)
        existing_document_data = request.session.get('step2_document_data')

    return render(request, 'journeys/create_patient_step2.html', {
        'form': form,
        'existing_document': existing_document_data
    })

@login_required
def create_profile_step3(request):
    if request.method == 'POST':
        form = ProfileStep3Form(request.POST)
        if form.is_valid():
            request.session['step3_data'] = form.cleaned_data
            return redirect('journeys:create_profile_confirmation')
    else:
        form = ProfileStep3Form(initial=request.session.get('step3_data', {}))

    return render(request, 'journeys/create_patient_step3.html', {'form': form})

@login_required
def create_profile_confirmation(request):
    step1_data = request.session.get('step1_data', {})
    step2_data = request.session.get('step2_data', {})
    step3_data = request.session.get('step3_data', {})
    
    condition_code = step1_data.get('condition_category')
    condition_choices_dict = dict(PatientProfile.CONDITION_CHOICES)
    condition_display = condition_choices_dict.get(condition_code, condition_code)
    
    privacy_code = step3_data.get('privacy_level')
    privacy_choices_dict = dict(PatientProfile.PRIVACY_CHOICES)
    privacy_display = privacy_choices_dict.get(privacy_code, privacy_code)

    if not all([step1_data, step2_data, step3_data]):
        messages.error(request, 'Thông tin chưa đầy đủ hoặc session đã hết hạn. Vui lòng bắt đầu lại.')
        return redirect('journeys:create_profile_step1')

    context = {
        'step1_data': step1_data,
        'step2_data': step2_data,
        'step3_data': step3_data,
        'image_data': request.session.get('step1_image_data'),
        'doc_data': request.session.get('step2_document_data'),
        'condition_display': condition_display,
        'privacy_display': privacy_display,
    }

    if request.method == 'POST':
        all_data = {**step1_data, **step2_data, **step3_data}
        all_data.pop('profile_image', None)
        all_data.pop('medical_documents', None)

        profile_image_file = get_file_from_session(request.session.get('step1_image_data'))
        medical_documents_file = get_file_from_session(request.session.get('step2_document_data'))

        try:
            with transaction.atomic():
                PatientProfile.objects.create(
                    family_user=request.user,
                    profile_image=profile_image_file,
                    medical_documents=medical_documents_file,
                    is_verified_by_admin=False,
                    **all_data
                )
            
            for key in list(request.session.keys()):
                if key.startswith('step'):
                    del request.session[key]
            
            messages.success(request, 'Hồ sơ hành trình của bé đã được gửi đi thành công và đang chờ quản trị viên phê duyệt.')
            return redirect('journeys:pending_approval')

        except Exception as e:
            messages.error(request, f'Đã có lỗi xảy ra khi lưu hồ sơ: {e}. Vui lòng thử lại.')
            return render(request, 'journeys/create_patient_confirmation.html', context)
    
    return render(request, 'journeys/create_patient_confirmation.html', context)