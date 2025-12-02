# apps/journeys/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.core.files.uploadedfile import InMemoryUploadedFile
import base64
import io
from django.urls import reverse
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
from apps.notifications.models import Notification  # [MỚI] Notification
from apps.community.models import PostComment       # [MỚI] PostComment

# ==============================================================================
# SECTION 1: CÁC VIEW CÔNG KHAI & CHI TIẾT
# ==============================================================================

def journey_list_view(request):
    # Tải trước các chiến dịch và nhật ký để tối ưu hiệu năng
    journeys = PatientProfile.objects.filter(
        is_verified_by_admin=True, 
        privacy_level='public',
        is_featured=True # Chỉ lấy các hành trình nổi bật
    ).prefetch_related(
        'campaigns', 
        'journal_entries'
    ).order_by('-created_at')[:3] # Giới hạn 3 hành trình nổi bật

    context = {'journeys': journeys}
    return render(request, 'journeys/journey_list.html', context)

def journey_detail_view(request, pk):
    """
    Hiển thị chi tiết hành trình.
    Xử lý: Đăng bài, Bình luận (có Reply), Like, Thông báo.
    """
    # Load dữ liệu tối ưu (bao gồm cả replies)
    profile = get_object_or_404(
        PatientProfile.objects.prefetch_related(
            'journal_entries__likes',
            'journal_entries__comments__author__profile',
            'journal_entries__comments__replies__author__profile' # Load replies
        ), 
        pk=pk
    )

    # Kiểm tra trạng thái theo dõi
    is_following = False
    if request.user.is_authenticated:
        is_following = profile.followers.filter(id=request.user.id).exists()

    comment_form = PostCommentForm()
    journal_form = JournalEntryForm()

    # Xử lý POST request
    if request.method == 'POST' and request.user.is_authenticated:
        
        # 1. XỬ LÝ BÌNH LUẬN & TRẢ LỜI (REPLY)
        if 'submit_comment' in request.POST:
            form_data = PostCommentForm(request.POST)
            if form_data.is_valid():
                journal_entry_id = request.POST.get('journal_entry_id')
                parent_id = request.POST.get('parent_id') # ID comment cha

                try:
                    journal_entry = profile.journal_entries.get(pk=journal_entry_id)
                    new_comment = form_data.save(commit=False)
                    new_comment.journal_entry = journal_entry
                    new_comment.author = request.user
                    
                    # Xử lý Reply
                    parent_comment = None
                    if parent_id:
                        parent_comment = PostComment.objects.filter(id=parent_id).first()
                        if parent_comment:
                            new_comment.parent = parent_comment
                    
                    new_comment.save()

                    # --- GỬI THÔNG BÁO ---
                    # A. Báo cho chủ hành trình (nếu người cmt không phải là chủ)
                    if profile.family_user != request.user:
                        Notification.objects.create(
                            sender=request.user,
                            recipient=profile.family_user,
                            title="Bình luận mới",
                            message=f"{request.user.last_name or request.user.username} đã bình luận trong hành trình của bé {profile.nickname}.",
                            link = reverse('journey_detail', args=[profile.pk]),
                            notification_type='comment'
                        )
                    
                    # B. Báo cho người được reply (nếu có)
                    if parent_comment and parent_comment.author != request.user and parent_comment.author != profile.family_user:
                         Notification.objects.create(
                            sender=request.user,
                            recipient=parent_comment.author,
                            title="Phản hồi mới",
                            message=f"{request.user.last_name or request.user.username} đã trả lời bình luận của bạn.",
                            link = reverse('journey_detail', args=[profile.pk]),
                            notification_type='comment'
                        )

                    messages.success(request, 'Đã gửi bình luận.')
                except JournalEntry.DoesNotExist:
                    messages.error(request, 'Bài viết không tồn tại.')
            return redirect('journeys:journey_detail', pk=pk)

        # 2. XỬ LÝ ĐĂNG BÀI VIẾT MỚI (CHỦ HÀNH TRÌNH)
        elif 'submit_journal_entry' in request.POST and request.user == profile.family_user:
            journal_form = JournalEntryForm(request.POST, request.FILES)
            if journal_form.is_valid():
                entry = journal_form.save(commit=False)
                entry.profile = profile
                entry.save()
                
                # --- GỬI THÔNG BÁO CHO FOLLOWER ---
                followers = profile.followers.all()
                for follower in followers:
                    if follower != request.user: 
                        Notification.objects.create(
                            sender=request.user,
                            recipient=follower,
                            title=f"Cập nhật từ {profile.nickname}",
                            message=f"Gia đình vừa đăng một nhật ký mới: {entry.title}",
                            link = reverse('journey_detail', args=[profile.pk]),
                            notification_type='system'
                        )

                messages.success(request, 'Đã đăng bài viết mới thành công!')
            else:
                messages.error(request, 'Đăng bài không thành công. Vui lòng kiểm tra lại.')
                # Trả về context để hiện lại modal lỗi
                context = {
                    'profile': profile, 
                    'comment_form': comment_form, 
                    'journal_form': journal_form, 
                    'open_modal_on_load': True,
                    'is_following': is_following
                }
                return render(request, 'journeys/journey_detail.html', context)
            return redirect('journeys:journey_detail', pk=pk)

        # 3. XỬ LÝ LIKE
        elif 'like_post' in request.POST:
            journal_entry_id = request.POST.get('journal_entry_id')
            try:
                entry = profile.journal_entries.get(pk=journal_entry_id)
                if request.user in entry.likes.all():
                    entry.likes.remove(request.user)
                else:
                    entry.likes.add(request.user)
            except JournalEntry.DoesNotExist:
                messages.error(request, 'Bài viết không tồn tại.')
            return redirect('journeys:journey_detail', pk=pk)

    context = {
        'profile': profile,
        'comment_form': comment_form,
        'journal_form': journal_form,
        'is_following': is_following, # Truyền trạng thái follow ra template
    }
    return render(request, 'journeys/journey_detail.html', context)

# [MỚI] View để Follow / Unfollow hành trình
@login_required
def toggle_follow_journey(request, pk):
    profile = get_object_or_404(PatientProfile, pk=pk)
    
    if profile.followers.filter(id=request.user.id).exists():
        profile.followers.remove(request.user)
        messages.info(request, f"Đã hủy theo dõi hành trình của bé {profile.nickname}.")
    else:
        profile.followers.add(request.user)
        messages.success(request, f"Đã theo dõi hành trình. Bạn sẽ nhận được thông báo khi có bài mới.")
        
        # Báo cho chủ nhà biết
        if profile.family_user != request.user:
            Notification.objects.create(
                sender=request.user,
                recipient=profile.family_user,
                title="Người quan tâm mới",
                message=f"{request.user.last_name or request.user.username} đã bắt đầu theo dõi hành trình của bé.",
                link=f"/users/profile/{request.user.id}/", # Link đến profile người follow
                notification_type='follow'
            )

    return redirect('journeys:journey_detail', pk=pk)


# ==============================================================================
# SECTION 2: CÁC VIEW CHO USER ĐÃ ĐĂNG NHẬP (PROFILE WIZARD)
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