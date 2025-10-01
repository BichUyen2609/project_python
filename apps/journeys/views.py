# apps/journeys/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.core.files.uploadedfile import InMemoryUploadedFile
import base64
import io
from datetime import date
from apps.community.forms import PostCommentForm
from apps.journeys.models import JournalEntry
from .models import PatientProfile
from .forms import ( # Giả định forms này cũng được chuyển sang app 'journeys'
    JournalEntryForm,
    ProfileStep1Form,
    ProfileStep2Form,
    ProfileStep3Form,
    PatientProfileUpdateForm
)

# SECTION 1: CÁC VIEW CÔNG KHAI
# =================================

def journey_list_view(request):
    # === THAY ĐỔI QUERY TẠI ĐÂY ===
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
    Hiển thị chi tiết một hành trình và xử lý các form:
    1. Đăng bài viết nhật ký mới (cho chủ sở hữu)
    2. Đăng bình luận (cho người dùng đã đăng nhập)
    3. Thích / Bỏ thích một bài viết (cho người dùng đã đăng nhập)
    """
    profile = get_object_or_404(
        PatientProfile.objects.prefetch_related(
            'journal_entries__likes',  # Tải trước danh sách người thích
            'journal_entries__comments__author__profile'
        ), 
        pk=pk
    )

    # Khởi tạo các form
    comment_form = PostCommentForm()
    journal_form = JournalEntryForm()

    # Xử lý các yêu cầu POST
    if request.method == 'POST' and request.user.is_authenticated:
        
        # XỬ LÝ KHI NGƯỜI DÙNG GỬI BÌNH LUẬN
        if 'submit_comment' in request.POST:
            form_data = PostCommentForm(request.POST)
            if form_data.is_valid():
                journal_entry_id = request.POST.get('journal_entry_id')
                try:
                    journal_entry = profile.journal_entries.get(pk=journal_entry_id)
                    new_comment = form_data.save(commit=False)
                    new_comment.journal_entry = journal_entry
                    new_comment.author = request.user
                    new_comment.save()
                    messages.success(request, 'Bình luận của bạn đã được gửi.')
                except JournalEntry.DoesNotExist:
                    messages.error(request, 'Bài viết không tồn tại.')
            else:
                messages.error(request, 'Nội dung bình luận không hợp lệ.')
            return redirect('journeys:journey_detail', pk=pk)

        # XỬ LÝ KHI CHỦ SỞ HỮU TẠO BÀI VIẾT MỚI
        elif 'submit_journal_entry' in request.POST and request.user == profile.family_user:
            journal_form = JournalEntryForm(request.POST, request.FILES)
            if journal_form.is_valid():
                entry = journal_form.save(commit=False)
                entry.profile = profile
                entry.save()
                messages.success(request, 'Đã đăng bài viết mới thành công!')
            else:
                messages.error(request, 'Đăng bài không thành công. Vui lòng kiểm tra lại.')
                context = {'profile': profile, 'comment_form': comment_form, 'journal_form': journal_form, 'open_modal_on_load': True}
                return render(request, 'journeys/journey_detail.html', context)
            return redirect('journeys:journey_detail', pk=pk)

        # XỬ LÝ KHI NGƯỜI DÙNG THÍCH/BỎ THÍCH BÀI VIẾT
        elif 'like_post' in request.POST:
            journal_entry_id = request.POST.get('journal_entry_id')
            try:
                entry = profile.journal_entries.get(pk=journal_entry_id)
                # Kiểm tra xem người dùng đã thích bài viết này chưa
                if request.user in entry.likes.all():
                    # Nếu đã thích, xóa lượt thích
                    entry.likes.remove(request.user)
                else:
                    # Nếu chưa thích, thêm lượt thích
                    entry.likes.add(request.user)
            except JournalEntry.DoesNotExist:
                messages.error(request, 'Bài viết không tồn tại.')
            return redirect('journeys:journey_detail', pk=pk)

    # Chuẩn bị context cho GET request
    context = {
        'profile': profile,
        'comment_form': comment_form,
        'journal_form': journal_form,
    }
    return render(request, 'journeys/journey_detail.html', context)
# SECTION 2: CÁC VIEW CHO USER ĐÃ ĐĂNG NHẬP
# ==========================================
@login_required
def journey_update_view(request, pk):
    """
    View để chủ sở hữu hành trình có thể cập nhật thông tin.
    """
    profile = get_object_or_404(PatientProfile, pk=pk)

    # BẢO MẬT: Đảm bảo chỉ chủ sở hữu mới có thể chỉnh sửa
    if request.user != profile.family_user:
        messages.error(request, "Bạn không có quyền chỉnh sửa hành trình này.")
        return redirect('journeys:journey_detail', pk=pk)

    if request.method == 'POST':
        form = PatientProfileUpdateForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Đã cập nhật thông tin hành trình thành công!")
            return redirect('journeys:journey_detail', pk=pk)
    else: # GET request
        form = PatientProfileUpdateForm(instance=profile)

    context = {
        'form': form,
        'profile': profile
    }
    return render(request, 'journeys/journey_update_form.html', context)
@login_required
def pending_approval_view(request):
    return render(request, 'journeys/pending_approval.html') # Sửa đường dẫn
def handle_file_upload_to_session(request, session_key, field_name):
    """Hàm trợ giúp xử lý file upload và lưu vào session dưới dạng base64."""
    file = request.FILES.get(field_name)
    if file:
        encoded_content = base64.b64encode(file.read()).decode('utf-8')
        request.session[session_key] = {
            'name': file.name,
            'content': encoded_content,
            'content_type': file.content_type,
        }
    # Nếu không có file mới, không ghi đè session
    elif session_key not in request.session:
        request.session[session_key] = None

def get_file_from_session(session_data):
    """Hàm trợ giúp tái tạo file từ dữ liệu base64 trong session."""
    if not session_data:
        return None
    content = base64.b64decode(session_data['content'])
    file = io.BytesIO(content)
    return InMemoryUploadedFile(
        file, None, session_data['name'], session_data['content_type'], len(content), None
    )

@login_required
def create_profile_step1(request):
    """Bước 1: Nhập thông tin cơ bản."""
    # ... (phần code kiểm tra đã có profile giữ nguyên)

    if request.method == 'POST':
        form = ProfileStep1Form(request.POST, request.FILES)
        if form.is_valid():
            # Lấy dữ liệu đã được làm sạch
            cleaned_data = form.cleaned_data

            dob = cleaned_data.get('date_of_birth')
            if isinstance(dob, date):
                cleaned_data['date_of_birth'] = dob.isoformat()
            
            # Tách đối tượng file ra khỏi dictionary trước khi lưu vào session
            # Chúng ta không cần lưu biến profile_image_file, chỉ cần xóa nó khỏi dict
            cleaned_data.pop('profile_image', None)
            
            # Lưu dữ liệu (đã an toàn, không còn file) vào session
            request.session['step1_data'] = cleaned_data
            
            # Bây giờ, sử dụng hàm helper để xử lý file một cách riêng biệt
            handle_file_upload_to_session(request, 'step1_image_data', 'profile_image')
            
            # Chuyển đổi date object sang string để lưu vào session (giữ nguyên)
            if isinstance(request.session['step1_data'].get('date_of_birth'), date):
                request.session['step1_data']['date_of_birth'] = request.session['step1_data']['date_of_birth'].isoformat()
            
            # Sửa lại redirect để có namespace
            return redirect('journeys:create_profile_step2') 
    else:
        # Lấy dữ liệu từ session để điền lại form nếu người dùng quay lại
        step1_data = request.session.get('step1_data', {})
        # Chúng ta không cần điền lại file, chỉ cần dữ liệu text
        form = ProfileStep1Form(initial=step1_data)
        existing_image_data = request.session.get('step1_image_data')

    # Sửa lại lệnh render để truyền thêm context mới
    return render(request, 'journeys/create_patient_step1.html', {
        'form': form,
        'existing_image': existing_image_data # Truyền thông tin file vào template
    })
@login_required
def create_profile_step2(request):
    """Bước 2: Chi tiết điều trị."""
    if request.method == 'POST':
        form = ProfileStep2Form(request.POST, request.FILES)
        if form.is_valid():
            cleaned_data = form.cleaned_data
            cleaned_data.pop('medical_documents', None)
            request.session['step2_data'] = cleaned_data
            handle_file_upload_to_session(request, 'step2_document_data', 'medical_documents')
            return redirect('journeys:create_profile_step3') 
    else:
        # Lấy dữ liệu từ session để điền lại form
        step2_data = request.session.get('step2_data', {})
        form = ProfileStep2Form(initial=step2_data)
        
        # === THÊM MỚI TẠI ĐÂY ===
        # Lấy thông tin file tài liệu đang được lưu trong session (nếu có)
        existing_document_data = request.session.get('step2_document_data')

    # Sửa lại lệnh render để truyền thêm context mới
    return render(request, 'journeys/create_patient_step2.html', {
        'form': form,
        'existing_document': existing_document_data # Truyền thông tin file vào template
    })
@login_required
def create_profile_step3(request):
    """Bước 3: Cài đặt riêng tư."""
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

     # === THÊM 2 DÒNG DEBUG VÀO ĐÂY ===
    print("\n--- DỮ LIỆU SESSION TẠI BƯỚC 4 ---")
    print("Step 1 Data:", request.session.get('step1_data'))
    # ====================================
    """Bước 4: Xem lại và xác nhận để tạo hồ sơ."""
    step1_data = request.session.get('step1_data', {})
    step2_data = request.session.get('step2_data', {})
    step3_data = request.session.get('step3_data', {})
     # Lấy tên hiển thị cho Tình trạng bệnh lý
    condition_code = step1_data.get('condition_category')
    condition_choices_dict = dict(PatientProfile.CONDITION_CHOICES)
    condition_display = condition_choices_dict.get(condition_code, condition_code)
    
    # Lấy tên hiển thị cho Mức độ riêng tư
    privacy_code = step3_data.get('privacy_level') # <-- Cần có step3_data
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
        'condition_display': condition_display, # Truyền vào đây
        'privacy_display': privacy_display,     # Cải tiến: truyền cả cái này
    }

    if request.method == 'POST':
        all_data = {**step1_data, **step2_data, **step3_data}
        
        # Xóa các trường file tạm thời khỏi dict chính
        all_data.pop('profile_image', None)
        all_data.pop('medical_documents', None)

        # Tái tạo file từ session
        profile_image_file = get_file_from_session(request.session.get('step1_image_data'))
        medical_documents_file = get_file_from_session(request.session.get('step2_document_data'))

        try:
            with transaction.atomic():
                PatientProfile.objects.create(
                    family_user=request.user,
                    profile_image=profile_image_file,
                    medical_documents=medical_documents_file,
                    is_verified_by_admin=False, # Mặc định là chưa duyệt
                    **all_data
                )
            
            # Xóa toàn bộ dữ liệu session sau khi tạo thành công
            for key in list(request.session.keys()):
                if key.startswith('step'):
                    del request.session[key]
            
            messages.success(request, 'Hồ sơ hành trình của bé đã được gửi đi thành công và đang chờ quản trị viên phê duyệt.')
            return redirect('journeys:pending_approval')

        except Exception as e:
            messages.error(request, f'Đã có lỗi xảy ra khi lưu hồ sơ: {e}. Vui lòng thử lại.')
            # Giữ lại context để người dùng có thể thử lại
            return render(request, 'journeys/create_patient_confirmation.html', context)
    
    return render(request, 'journeys/create_patient_confirmation.html', context)
