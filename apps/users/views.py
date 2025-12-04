# apps/users/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.db.models import Sum, Count, Q, F
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.db.models.functions import TruncMonth
from apps.community.models import UserFollow
import json # Để chuyển dữ liệu sang JSON cho biểu đồ JS

# Import Models từ các app khác
from apps.journeys.models import PatientProfile, JournalEntry
from apps.community.models import CommunityEvent, PostComment, UserFollow, ForumPost, ForumTopic
from apps.knowledge.models import KnowledgeArticle
from apps.fundraising.models import Donation, FundraisingCampaign


from .models import UserProfile 
import re

# Import Forms
from apps.journeys.forms import JournalEntryForm
from .forms import (
    RegistrationForm, LoginForm, 
    ExpertVerificationForm, UserUpdateForm, ProfileUpdateForm
)


def is_conversation_closer(content):
    """
    Kiểm tra xem comment có phải là câu chốt (cảm ơn, xã giao) không cần trả lời hay không.
    True: Là câu chốt (Bỏ qua)
    False: Là câu hỏi/vấn đề (Cần đếm)
    """
    text = content.lower().strip()
    
    # 1. Ưu tiên cao nhất: Nếu có dấu hỏi chấm (?) -> Chắc chắn là câu hỏi -> Cần trả lời
    if '?' in text:
        return False

    # 2. Danh sách từ khóa mang tính chất kết thúc/cảm ơn
    closing_keywords = [
        'cảm ơn', 'cam on', 'thank', 'thanks', 
        'dạ vâng', 'da vang', 'vâng ạ', 'vang a', 
        'ok', 'okay', 'đã rõ', 'da ro', 'hiểu rồi', 
        'tuyệt vời', 'chúc bác sĩ', 'chuc bac si'
    ]

    # 3. Logic kiểm tra: 
    # Nếu comment ngắn (dưới 50 ký tự) VÀ chứa từ khóa kết thúc -> Bỏ qua
    if len(text) < 50:
        for keyword in closing_keywords:
            if keyword in text:
                return True
                
    # 4. Trường hợp comment quá ngắn (dưới 5 ký tự) mà không có dấu ? (VD: "Dạ", "Vâng") -> Bỏ qua
    if len(text) < 5:
        return True

    return False

# ==============================================================================
# 1. AUTHENTICATION (Đăng ký, Đăng nhập, Đăng xuất)
# ==============================================================================

def register_view(request):
    if request.user.is_authenticated:
        return redirect('core:home')
        
    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            
            # Redirect dựa trên loại tài khoản
            if user.profile.user_type == 'family':
                messages.success(request, 'Đăng ký thành công! Mời bạn tạo hồ sơ cho bé.')
                return redirect('journeys:create_profile_step1')
            elif user.profile.user_type == 'expert':
                messages.success(request, 'Chào mừng chuyên gia! Vui lòng cập nhật thông tin xác minh.')
                return redirect('users:dashboard')
            else:
                messages.success(request, f'Chào mừng {user.username} gia nhập cộng đồng!')
                return redirect('users:dashboard')
    else:
        form = RegistrationForm()
        
    return render(request, 'users/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('core:home')
    
    form = LoginForm()
    if request.method == 'POST':
        username_post = request.POST.get('username')
        password_post = request.POST.get('password')
        
        user = authenticate(request, username=username_post, password=password_post)

        if user is not None:
            login(request, user)
            if user.is_staff:
                return redirect('/quan-ly/')
            return redirect('users:dashboard')
        else:
            messages.error(request, 'Tên đăng nhập hoặc mật khẩu không chính xác.')
            form = LoginForm(request.POST)
            
    return render(request, 'users/login.html', {'form': form})


@login_required
def logout_view(request):
    logout(request)
    messages.success(request, 'Bạn đã đăng xuất thành công.')
    return redirect('core:home')


# ==============================================================================
# 2. DASHBOARD (BẢNG ĐIỀU KHIỂN TRUNG TÂM)
# ==============================================================================

@login_required
def dashboard_view(request):
    """
    Bảng điều khiển thông minh, tự động hiển thị giao diện phù hợp
    dựa trên `user_type` của người dùng.
    """
    user = request.user
    profile = user.profile
    
    # Context cơ bản
    context = {
        'profile': profile,
        'today': timezone.now().date(),
    }

    # --- CHUẨN BỊ FORM CHO TRƯỜNG HỢP LỖI HOẶC LẦN ĐẦU ---
    if profile.user_type == 'family':
        if 'journal_form' not in context:
            context['journal_form'] = JournalEntryForm()
            
    elif profile.user_type == 'expert':
        context['verify_form'] = ExpertVerificationForm(instance=profile)

    # === XỬ LÝ POST REQUEST (Journal/Verification) ===
    if request.method == 'POST':
        # Logic gửi hồ sơ xác minh cho Expert
        if profile.user_type == 'expert' and 'submit_verification' in request.POST:
            verify_form = ExpertVerificationForm(request.POST, request.FILES, instance=profile)
            if verify_form.is_valid():
                expert = verify_form.save(commit=False)
                expert.verification_status = 'pending'
                expert.save()
                messages.success(request, 'Đã gửi hồ sơ. Chúng tôi sẽ xét duyệt sớm nhất!')
                return redirect('users:dashboard')
            else:
                messages.error(request, 'Vui lòng kiểm tra lại thông tin hồ sơ.')
                context['verify_form'] = verify_form # Gán lại form lỗi để hiển thị
        
        # Logic đăng bài nhật ký cho Family
        if profile.user_type == 'family' and 'submit_journal' in request.POST:
            if hasattr(user, 'patient_profile'):
                journal_form = JournalEntryForm(request.POST, request.FILES)
                if journal_form.is_valid():
                    entry = journal_form.save(commit=False)
                    entry.profile = user.patient_profile
                    entry.save()
                    messages.success(request, 'Đã đăng nhật ký thành công!')
                    return redirect('users:dashboard')
                else:
                    context['journal_form'] = journal_form
                    context['open_modal_on_load'] = True 
                    messages.error(request, 'Lỗi đăng bài. Vui lòng kiểm tra lại thông tin.')


    # === BƯỚC 2: CHUẨN BỊ DỮ LIỆU HIỂN THỊ (GET) ===

    # -----------------------------------------------------------
    # CASE A: GIA ĐÌNH BỆNH NHI
    # -----------------------------------------------------------
    if profile.user_type == 'family':
        try:
            patient_profile = user.patient_profile
            context['patient_profile'] = patient_profile
            
            # Thống kê
            context['posts_count'] = patient_profile.journal_entries.count()
            context['supporters_count'] = patient_profile.total_engagement_count 
            context['connections_count'] = patient_profile.unique_commenters_count

            # Dữ liệu hiển thị
            context['recent_activities'] = patient_profile.journal_entries.order_by('-created_at')[:3]
            context['upcoming_events'] = CommunityEvent.objects.filter(
                attendees=user, start_time__gte=timezone.now()
            ).order_by('start_time')[:2]
            context['milestones'] = patient_profile.journal_entries.filter(is_milestone=True).order_by('created_at')

            # Avatar người ủng hộ
            journal_entry_ids = patient_profile.journal_entries.values_list('id', flat=True)
            commenter_ids = PostComment.objects.filter(
                journal_entry_id__in=journal_entry_ids
            ).exclude(author=user).values_list('author_id', flat=True).distinct()
            
            context['supporter_profiles'] = UserProfile.objects.filter(user_id__in=commenter_ids)[:5]

        except PatientProfile.DoesNotExist:
            context['patient_profile'] = None

    # -----------------------------------------------------------
    # CASE B: CHUYÊN GIA / BÁC SĨ (Expert)
    # -----------------------------------------------------------
    
    
    elif profile.user_type == 'expert':
    
    # 1. LẤY BÀI VIẾT (Giữ nguyên)
        candidates = ForumPost.objects.filter(
            Q(status='published') | Q(status='pending'),
            group__isnull=True
        ).prefetch_related('comments__author__profile')
        
        pending_questions = []

        # 2. LOGIC MỚI: ĐẾM SỐ COMMENT CHƯA TRẢ LỜI
        for post in candidates:
            all_comments = list(post.comments.all())
            
            if not all_comments:
                post.unread_count = "Mới" 
                pending_questions.append(post)
                continue

            # Duyệt ngược từ comment mới nhất về cũ nhất
            unread_count = 0
            
            for comment in reversed(all_comments):
                # Nếu gặp Expert (chính mình hoặc expert khác) -> Dừng ngay
                # Lý do: Expert đã tham gia hội thoại, nghĩa là các comment user trước đó đã được xử lý
                if comment.author.profile.user_type == 'expert':
                    break
                
                else:
                    # --- THUẬT TOÁN LỌC Ở ĐÂY ---
                    # Kiểm tra xem comment của user có phải là "Cảm ơn" hay không
                    if is_conversation_closer(comment.content):
                        # Nếu là câu cảm ơn -> Bỏ qua, không tăng biến đếm, 
                        # nhưng VẪN TIẾP TỤC vòng lặp để tìm các câu hỏi trước đó (nếu có)
                        continue 
                    else:
                        # Nếu là câu hỏi thực sự -> Tăng biến đếm
                        unread_count += 1
            
            # Logic hiển thị:
            # Nếu đếm được > 0 câu hỏi thực sự -> Hiện số
            if unread_count > 0:
                post.unread_count = unread_count
                pending_questions.append(post)
        
        # Sắp xếp: Bài nào nhiều tin chưa đọc nhất lên đầu
        pending_questions.sort(key=lambda x: x.created_at, reverse=True)

        # Gán Context (Giữ nguyên)
        context['recent_questions'] = pending_questions 
        context['pending_questions_count'] = len(pending_questions)

        # 3. CÁC THỐNG KÊ KHÁC (Giữ nguyên)
        all_articles = KnowledgeArticle.objects.filter(author=user).order_by('-created_at')
        context['expert_articles'] = all_articles
        context['total_articles'] = all_articles.count()
        context['total_views'] = all_articles.aggregate(Sum('views'))['views__sum'] or 0

        context['answered_questions_count'] = ForumPost.objects.filter(comments__author=user).distinct().count()
        
        context['recent_comments'] = PostComment.objects.filter(author=user).select_related('post').order_by('-created_at')[:5]
        context['total_comments'] = PostComment.objects.filter(author=user).count()
        context['followers_count'] = UserFollow.objects.filter(followed_user=user).count()

        my_events = CommunityEvent.objects.filter(organizer=user).order_by('-start_time')
        context['my_events'] = my_events
        context['my_events_count'] = my_events.count()
        
        context['verify_form'] = ExpertVerificationForm(instance=profile)
        
    # -----------------------------------------------------------
    # CASE C: NHÀ HẢO TÂM (DONOR)
    # -----------------------------------------------------------
    elif profile.user_type == 'donor':
        
        # 1. Thống kê Quyên góp
        donations = Donation.objects.filter(donor=user, status='success').order_by('-created_at')
        
        total_donated = donations.aggregate(Sum('amount'))['amount__sum'] or 0
        donation_count = donations.count()

        # 2. Số trẻ em đã giúp đỡ
        supported_campaign_ids = donations.values_list('campaign_id', flat=True).distinct()
        
        children_helped_count = FundraisingCampaign.objects.filter(
            id__in=supported_campaign_ids
        ).values('profile').distinct().count()

        # 3. Feed cá nhân hóa
        related_profiles = PatientProfile.objects.filter(campaigns__id__in=supported_campaign_ids).distinct()
        
        recent_updates = JournalEntry.objects.filter(
            profile__in=related_profiles
        ).select_related('profile').order_by('-created_at')[:5]

        # 4. Sự kiện đã tham gia
        joined_events = CommunityEvent.objects.filter(attendees=user).order_by('-start_time')
        
        # 5. Gợi ý chiến dịch (Tất cả active, ưu tiên Urgent)
        suggested_campaigns = FundraisingCampaign.objects.filter(
            status='active'
        ).annotate(
            percent_raised=F('current_amount') * 100 / F('goal_amount')
        ).order_by(
            '-profile__is_featured', 
            '-percent_raised',       
            '-created_at'            
        )[:3]

        # 6. Biểu đồ xu hướng (6 tháng)
        six_months_ago = timezone.now() - timezone.timedelta(days=180)
        
        monthly_stats = Donation.objects.filter(
            donor=user, 
            status='success',
            created_at__gte=six_months_ago
        ).annotate(
            month=TruncMonth('created_at')
        ).values('month').annotate(
            total=Sum('amount')
        ).order_by('month')

        chart_labels = []
        chart_data = []
        for entry in monthly_stats:
            chart_labels.append(entry['month'].strftime("Tháng %m/%Y"))
            chart_data.append(float(entry['total']))

        # --- Gán Context Donor ---
        context['total_donated'] = total_donated
        context['donation_count'] = donation_count
        context['children_helped_count'] = children_helped_count
        context['recent_donations'] = donations[:5]
        context['recent_updates'] = recent_updates
        context['joined_events'] = joined_events
        context['joined_events_count'] = joined_events.count()
        context['suggested_campaigns'] = suggested_campaigns
        context['chart_labels'] = json.dumps(chart_labels)
        context['chart_data'] = json.dumps(chart_data)
        context['has_chart_data'] = bool(chart_data)

    # -----------------------------------------------------------
    # CASE D: TÌNH NGUYỆN VIÊN (VOLUNTEER)
    # -----------------------------------------------------------
    elif profile.user_type == 'volunteer':
        
        # 1. Thống kê hoạt động
        my_events = CommunityEvent.objects.filter(attendees=user)
        events_count = my_events.count()
        
        # Tính điểm năng nổ
        comment_count = PostComment.objects.filter(author=user).count()
        activity_points = (events_count * 10) + (comment_count * 2)

        # 2. Hệ thống Cấp độ
        if activity_points < 50:
            rank_title = "Tình nguyện viên Mới"
            rank_icon = "fas fa-seedling text-success"
            next_rank_target = 50
        elif activity_points < 150:
            rank_title = "Chiến sĩ Hoạt động"
            rank_icon = "fas fa-fire text-warning"
            next_rank_target = 150
        else:
            rank_title = "Đại sứ Nhân ái"
            rank_icon = "fas fa-medal text-primary"
            next_rank_target = 500 

        # Tính % tiến độ
        progress_percent = 0
        if next_rank_target > 0:
            progress_percent = min(int((activity_points / next_rank_target) * 100), 100)

        # 3. Nhiệm vụ sắp tới
        upcoming_missions = my_events.filter(
            start_time__gte=timezone.now()
        ).order_by('start_time')

        # 4. Bảng nhiệm vụ mới (Gợi ý)
        available_missions = CommunityEvent.objects.filter(
            start_time__gte=timezone.now()
        ).exclude(
            attendees=user
        ).order_by('start_time')[:4]

        # 5. Tin tức cộng đồng
        community_news = ForumPost.objects.filter(status='published').order_by('-created_at')[:5]

        # --- Gán Context Volunteer ---
        context['events_count'] = events_count
        context['activity_points'] = activity_points
        context['rank_title'] = rank_title
        context['rank_icon'] = rank_icon
        context['next_rank_target'] = next_rank_target
        context['progress_percent'] = progress_percent
        context['upcoming_missions'] = upcoming_missions
        context['available_missions'] = available_missions
        context['community_news'] = community_news

    # === BƯỚC 3: Trả về template ===
    return render(request, 'users/dashboard.html', context)

# ==============================================================================
# 3. SETTINGS (CÀI ĐẶT TÀI KHOẢN)
# ==============================================================================

@login_required
def settings_view(request):
    user = request.user
    profile = user.profile
    
    # Khởi tạo form chuyên gia là None mặc định
    e_form = None

    if request.method == 'POST':
        u_form = UserUpdateForm(request.POST, instance=user)
        p_form = ProfileUpdateForm(request.POST, request.FILES, instance=profile)
        
        # Nếu là Expert thì khởi tạo thêm form chuyên gia
        if profile.user_type == 'expert':
            e_form = ExpertVerificationForm(request.POST, request.FILES, instance=profile)

        # Kiểm tra tính hợp lệ
        u_valid = u_form.is_valid()
        p_valid = p_form.is_valid()
        e_valid = True # Mặc định là True nếu không phải expert

        if profile.user_type == 'expert':
            e_valid = e_form.is_valid()

        if u_valid and p_valid and e_valid:
            u_form.save()
            
            # Xử lý riêng cho profile
            profile_obj = p_form.save(commit=False)
            
            if profile.user_type == 'expert':
                # Lưu các trường của expert vào profile_obj
                profile_obj.specialization = e_form.cleaned_data['specialization']
                profile_obj.workplace = e_form.cleaned_data['workplace']
                
                # Nếu có upload tài liệu mới -> Reset về trạng thái chờ duyệt
                if 'verification_document' in request.FILES:
                    profile_obj.verification_document = request.FILES['verification_document']
                    profile_obj.verification_status = 'pending'
            
            profile_obj.save()
            
            messages.success(request, 'Thông tin tài khoản đã được cập nhật!')
            return redirect('users:settings')
        else:
            messages.error(request, 'Có lỗi xảy ra. Vui lòng kiểm tra lại thông tin.')
    else:
        u_form = UserUpdateForm(instance=user)
        p_form = ProfileUpdateForm(instance=profile)
        
        if profile.user_type == 'expert':
            e_form = ExpertVerificationForm(instance=profile)

    context = {
        'u_form': u_form,
        'p_form': p_form,
        'e_form': e_form, # Truyền form chuyên gia sang template
    }
    return render(request, 'users/settings.html', context)

def user_profile_view(request, pk):
    """
    Trang cá nhân công khai của một người dùng bất kỳ.
    """
    target_user = get_object_or_404(User, pk=pk)
    
    # Lấy thông tin phụ (Profile)
    # Lưu ý: user.profile luôn tồn tại nếu logic đăng ký đã chuẩn
    user_profile = getattr(target_user, 'profile', None)

    # Thống kê cơ bản
    stats = {
        'joined_at': target_user.date_joined,
        'posts_count': target_user.forum_posts.filter(status='published').count(),
        'followers_count': target_user.followers.count(),
        'following_count': target_user.following.count(),
    }

    # Kiểm tra trạng thái theo dõi (nếu người xem đã đăng nhập)
    is_following = False
    if request.user.is_authenticated and request.user != target_user:
        is_following = UserFollow.objects.filter(follower=request.user, followed_user=target_user).exists()

    # Lấy bài viết gần đây của người này
    recent_posts = target_user.forum_posts.filter(status='published').order_by('-created_at')[:5]

    context = {
        'target_user': target_user,
        'user_profile': user_profile,
        'stats': stats,
        'is_following': is_following,
        'recent_posts': recent_posts,
    }
    return render(request, 'users/profile.html', context)