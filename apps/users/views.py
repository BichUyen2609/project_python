# apps/users/views.py
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone

# Import các model và form cần thiết từ các app khác
from apps.journeys.models import PatientProfile
from apps.community.models import CommunityEvent
from apps.journeys.forms import JournalEntryForm
from .forms import RegistrationForm, LoginForm
from django.contrib.auth import authenticate, login, logout
from apps.community.models import CommunityEvent, PostComment  # <-- THÊM IMPORT PostComment
from .models import UserProfile                             # <-- THÊM IMPORT UserProfile
@login_required
def dashboard_view(request):
    """
    Hiển thị và xử lý logic cho Bảng điều khiển của người dùng.
    Đã sửa lỗi cấu trúc và kết hợp tất cả logic.
    """
    # Khai báo các biến cần dùng ở đầu hàm
    user = request.user
    profile = user.profile
    context = {
        'profile': profile,
    }

    # === BƯỚC 1: Xử lý yêu cầu POST (khi người dùng gửi form tạo bài viết) ===
    if request.method == 'POST':
        if profile.user_type == 'family' and hasattr(user, 'patient_profile'):
            journal_form = JournalEntryForm(request.POST, request.FILES)
            if journal_form.is_valid():
                entry = journal_form.save(commit=False)
                entry.profile = user.patient_profile
                entry.save()
                messages.success(request, 'Đã đăng bài viết mới thành công!')
                return redirect('users:dashboard') 
            else:
                # Nếu form không hợp lệ, giữ lại form có lỗi và chuẩn bị mở lại modal
                context['journal_form'] = journal_form
                context['open_modal_on_load'] = True 
                messages.error(request, 'Đăng bài không thành công. Vui lòng kiểm tra lại thông tin.')
        else:
            messages.error(request, 'Hành động không được phép.')
            return redirect('users:dashboard')

    # === BƯỚC 2: Chuẩn bị dữ liệu cho giao diện (cho yêu cầu GET hoặc khi form POST bị lỗi) ===
    
    # Luôn tạo một form mới cho modal nếu nó chưa tồn tại trong context
    if 'journal_form' not in context:
        context['journal_form'] = JournalEntryForm()

    # Nếu là tài khoản gia đình, lấy tất cả dữ liệu thật cần thiết
    if profile.user_type == 'family':
        try:
            patient_profile = user.patient_profile
            context['patient_profile'] = patient_profile

            # Lấy các số liệu thật cho dashboard
            context['posts_count'] = patient_profile.journal_entries.count()
            context['supporters_count'] = patient_profile.total_engagement_count 
            context['connections_count'] = patient_profile.unique_commenters_count

            # Lấy 3 hoạt động (bài đăng nhật ký) gần nhất
            context['recent_activities'] = patient_profile.journal_entries.order_by('-created_at')[:3]
            
            # Lấy 2 sự kiện cộng đồng sắp diễn ra mà người dùng tham gia
            context['upcoming_events'] = CommunityEvent.objects.filter(
                attendees=user,
                start_time__gte=timezone.now()
            ).order_by('start_time')[:2]
            milestones = patient_profile.journal_entries.filter(is_milestone=True).order_by('created_at')
            context['milestones'] = milestones
            context['today'] = timezone.now().date() # Gửi ngày hôm nay ra template để so sánh

            # 2. Dữ liệu cho "Mạng Lưới Hỗ Trợ" (lấy avatar)
            # Lấy ID của những người đã bình luận
            journal_entry_ids = patient_profile.journal_entries.values_list('id', flat=True)
            commenter_ids = PostComment.objects.filter(
                journal_entry_id__in=journal_entry_ids
            ).exclude(
                author=user # <-- THÊM DÒNG EXCLUDE Ở ĐÂY
            ).values_list('author_id', flat=True).distinct()
            
            # Lấy 5 hồ sơ người dùng (UserProfile) của những người đó để hiển thị avatar
            supporter_profiles = UserProfile.objects.filter(user_id__in=commenter_ids)[:5]
            context['supporter_profiles'] = supporter_profiles

        except PatientProfile.DoesNotExist:
            context['patient_profile'] = None
    
    # === BƯỚC 3: Trả về template với toàn bộ context đã chuẩn bị ===
    return render(request, 'users/dashboard.html', context)

def register_view(request):
    if request.user.is_authenticated:
        return redirect('core:home') # Nên dùng namespace
        
    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            
            if user.profile.user_type == 'family':
                messages.success(request, 'Đăng ký thành công! Mời bạn bắt đầu tạo hành trình cho bé.')
                return redirect('journeys:create_profile_step1') # Sửa redirect
            else:
                messages.success(request, f'Chào mừng {user.username}!')
                return redirect('users:dashboard') # Sửa redirect
    else:
        form = RegistrationForm()
        
    return render(request, 'users/register.html', {'form': form}) # Sửa đường dẫn template

# apps/users/views.py

def login_view(request):
    if request.user.is_authenticated:
        return redirect('core:home')
    
    # Khởi tạo form trống cho lần truy cập đầu tiên (GET request)
    form = LoginForm()

    if request.method == 'POST':
        # Lấy dữ liệu trực tiếp từ POST request
        username_post = request.POST.get('username')
        password_post = request.POST.get('password')

        # In ra để kiểm tra xem server có nhận đúng dữ liệu không
        print(f"--- Đang thử xác thực cho người dùng: '{username_post}' ---")

        # Tường minh gọi hàm authenticate
        user = authenticate(request, username=username_post, password=password_post)

        if user is not None:
            # Nếu xác thực thành công
            print(f"--- Xác thực THÀNH CÔNG cho người dùng: {user.username} ---")
            login(request, user)
            
            # Kiểm tra và chuyển hướng
            if user.is_superuser or user.is_staff:
                return redirect('/admin/')
            else:
                return redirect('users:dashboard')
        else:
            # Nếu xác thực thất bại
            print(f"--- Xác thực THẤT BẠI cho người dùng: '{username_post}' ---")
            messages.error(request, 'Tên đăng nhập hoặc mật khẩu không chính xác.')
            # Vẫn truyền form vào context để render lại trang login
            form = LoginForm(request.POST) 
            return render(request, 'users/login.html', {'form': form})
            
    # Xử lý cho GET request
    return render(request, 'users/login.html', {'form': form})
# === KẾT THÚC THAY THẾ TẠI ĐÂY ===

@login_required
def logout_view(request):
    """
    Xử lý đăng xuất.
    """
    logout(request)
    messages.success(request, 'Bạn đã đăng xuất thành công.')
    return redirect('core:home')