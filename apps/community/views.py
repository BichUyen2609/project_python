from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.contrib import messages
from django.utils import timezone
from django.http import HttpResponseForbidden
from django.contrib.auth.models import User

# Import Models
from .models import (
    ForumTopic, ForumPost, CommunityEvent, PostComment, 
    CommunityGroup, GroupMember, UserFollow
)
# Import Forms
from .forms import (
    ForumPostForm, PostCommentForm, 
    CommunityGroupForm, CommunityEventForm
)

# ==============================================================================
# 1. DASHBOARD & GLOBAL LISTS
# ==============================================================================

def community_dashboard(request):
    """
    Trang chủ cộng đồng.
    LOGIC HIỂN THỊ:
    1. Chỉ lấy bài đã xuất bản (status='published').
    2. Lọc riêng tư:
       - Hoặc là bài viết Chung (group là Null).
       - Hoặc là bài viết thuộc Nhóm CÔNG KHAI (privacy='public').
    => Bài trong Nhóm KÍN (Private) hoặc bài CHỜ DUYỆT (Pending) sẽ bị ẩn.
    """
    
    # 1. Danh sách Chủ đề
    topics = ForumTopic.objects.all()
    
    # 2. Nhóm nổi bật
    featured_groups = CommunityGroup.objects.filter(is_official=True).annotate(
        num_members=Count('groupmember', filter=Q(groupmember__status='approved'))
    ).order_by('-num_members')[:5]

    # 3. Query cơ bản: Bài viết đã Published
    base_query = ForumPost.objects.filter(status='published')
    
    # 4. Filter Quyền riêng tư
    privacy_filter = Q(group__isnull=True) | Q(group__privacy='public')
    
    # 5. Lấy bài viết mới nhất
    recent_posts = base_query.filter(privacy_filter).select_related('author', 'topic', 'group').annotate(
        comment_count=Count('comments')
    ).order_by('-created_at')[:10]

    # 6. Tìm kiếm (Áp dụng cùng logic filter)
    query = request.GET.get('q')
    if query:
        recent_posts = base_query.filter(privacy_filter).filter(
            Q(title__icontains=query) | Q(content__icontains=query)
        ).select_related('author', 'topic', 'group').distinct().order_by('-created_at')

    # 7. Sự kiện & Thống kê
    upcoming_events = CommunityEvent.objects.filter(start_time__gte=timezone.now()).order_by('start_time')[:3]
    
    total_posts = ForumPost.objects.filter(status='published').count()
    total_members = User.objects.count()
    
    today = timezone.now().date()
    activity_today = ForumPost.objects.filter(created_at__date=today).count() + \
                     PostComment.objects.filter(created_at__date=today).count()

    context = {
        'topics': topics,
        'featured_groups': featured_groups,
        'recent_posts': recent_posts,
        'upcoming_events': upcoming_events,
        'total_posts': total_posts,
        'total_members': total_members,
        'activity_today': activity_today,
    }
    return render(request, 'community/dashboard.html', context)


def topic_detail(request, slug):
    """Xem chi tiết chủ đề"""
    topic = get_object_or_404(ForumTopic, slug=slug)
    posts = topic.posts.filter(status='published').select_related('author').annotate(
        comment_count=Count('comments')
    ).order_by('-created_at')

    return render(request, 'community/topic_detail.html', {
        'topic': topic,
        'posts': posts
    })


# ==============================================================================
# 2. POSTS & COMMENTS (BÀI VIẾT)
# ==============================================================================

def post_detail(request, slug):
    """Chi tiết bài viết + Check quyền xem nhóm kín"""
    post = get_object_or_404(ForumPost, slug=slug)

    # 1. Kiểm tra quyền xem (Privacy Check)
    if post.group and post.group.privacy == 'private':
        has_access = False
        if request.user.is_authenticated:
            # Thành viên đã được duyệt mới xem được
            if GroupMember.objects.filter(group=post.group, user=request.user, status='approved').exists():
                has_access = True
            if request.user.is_superuser:
                has_access = True
        
        if not has_access:
            return render(request, 'community/permission_denied.html', {
                'message': 'Đây là bài viết trong Nhóm Riêng Tư. Bạn cần tham gia nhóm để xem nội dung.'
            })

    # 2. Kiểm tra trạng thái bài viết (Pending)
    if post.status != 'published':
        # Chỉ Tác giả, Admin nhóm hoặc Staff mới xem được bài chờ duyệt
        is_author = (request.user == post.author)
        is_group_admin = False
        if post.group and request.user.is_authenticated:
             is_group_admin = GroupMember.objects.filter(group=post.group, user=request.user, role='admin').exists()
        
        if not (is_author or is_group_admin or request.user.is_staff):
            messages.warning(request, "Bài viết này đang chờ duyệt hoặc không tồn tại.")
            return redirect('community:dashboard')

    # Tăng view
    session_key = f'viewed_post_{post.id}'
    if not request.session.get(session_key, False):
        post.views += 1
        post.save()
        request.session[session_key] = True

    # Comments & Likes
    comments = post.comments.filter(parent=None).select_related('author').prefetch_related('replies__author')
    
    is_liked = False
    is_following_author = False
    if request.user.is_authenticated:
        is_liked = post.likes.filter(id=request.user.id).exists()
        is_following_author = UserFollow.objects.filter(follower=request.user, followed_user=post.author).exists()

    # Xử lý Comment
    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect('login')
        
        form = PostCommentForm(request.POST)
        if form.is_valid():
            new_comment = form.save(commit=False)
            new_comment.post = post
            new_comment.author = request.user
            parent_id = request.POST.get('parent_id')
            if parent_id:
                parent_comment = PostComment.objects.filter(id=parent_id).first()
                if parent_comment:
                    new_comment.parent = parent_comment
            new_comment.save()
            messages.success(request, "Đã gửi bình luận!")
            return redirect('community:post_detail', slug=slug)
    else:
        form = PostCommentForm()

    return render(request, 'community/post_detail.html', {
        'post': post,
        'comments': comments,
        'form': form,
        'is_liked': is_liked,
        'is_following_author': is_following_author,
    })


@login_required
def create_post(request):
    """
    Tạo bài viết mới.
    LOGIC DUYỆT BÀI QUAN TRỌNG:
    - Nếu có nhóm:
        + Admin nhóm đăng -> Published (Hiện luôn).
        + Member đăng -> Pending (Chờ duyệt).
    - Nếu không nhóm (Global) -> Published.
    """
    initial_data = {}
    group_slug = request.GET.get('group')
    target_group = None
    
    # 1. Lấy nhóm từ URL (nếu có)
    if group_slug:
        target_group = get_object_or_404(CommunityGroup, slug=group_slug)

    if request.method == 'POST':
        form = ForumPostForm(request.POST)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            
            # [QUAN TRỌNG] Gán nhóm thủ công cho bài viết (vì form không có field group)
            if target_group:
                post.group = target_group
            
            # --- XỬ LÝ TRẠNG THÁI DUYỆT ---
            if post.group:
                # Kiểm tra: User có phải Admin nhóm này không?
                is_group_admin = GroupMember.objects.filter(
                    group=post.group, user=request.user, role='admin'
                ).exists()
                
                if is_group_admin:
                    post.status = 'published' # Admin đăng -> Hiện luôn
                    msg = "Bài viết của Quản trị viên đã được đăng ngay!"
                else:
                    post.status = 'pending'   # Member đăng -> Chờ duyệt
                    msg = "Bài viết đã gửi thành công! Vui lòng chờ Quản trị viên nhóm phê duyệt."
            else:
                # Đăng Global (Chủ đề chung) -> Hiện luôn
                post.status = 'published' 
                msg = "Đăng bài thảo luận thành công!"

            post.save()
            messages.success(request, msg)
            
            # Redirect
            if post.group:
                return redirect('community:group_detail', slug=post.group.slug)
            return redirect('community:dashboard')
    else:
        form = ForumPostForm(initial=initial_data)

    return render(request, 'community/create_post.html', {
        'form': form, 
        'target_group': target_group
    })


@login_required
def toggle_like(request, slug):
    post = get_object_or_404(ForumPost, slug=slug)
    if post.likes.filter(id=request.user.id).exists():
        post.likes.remove(request.user)
    else:
        post.likes.add(request.user)
    return redirect('community:post_detail', slug=slug)


@login_required
def toggle_follow(request, username):
    target_user = get_object_or_404(User, username=username)
    if target_user == request.user:
        messages.error(request, "Bạn không thể tự theo dõi chính mình.")
        return redirect('community:dashboard')

    follow, created = UserFollow.objects.get_or_create(follower=request.user, followed_user=target_user)
    if not created:
        follow.delete()
        messages.info(request, f"Đã hủy theo dõi {target_user.username}")
    else:
        messages.success(request, f"Đang theo dõi {target_user.username}")
        
    return redirect(request.META.get('HTTP_REFERER', 'community:dashboard'))


# ==============================================================================
# 3. GROUPS (NHÓM)
# ==============================================================================

def group_list(request):
    """Danh sách nhóm"""
    # Sắp xếp: Nhóm chính thức lên đầu, sau đó theo số thành viên
    groups = CommunityGroup.objects.annotate(
        num_members=Count('groupmember', filter=Q(groupmember__status='approved'))
    ).order_by('-is_official', '-num_members')
    
    my_groups = []
    if request.user.is_authenticated:
        # Lấy các nhóm user đã tham gia
        my_groups = CommunityGroup.objects.filter(members=request.user)

    return render(request, 'community/group_list.html', {
        'groups': groups,
        'my_groups': my_groups
    })


@login_required
def create_group(request):
    """Tạo nhóm mới"""
    if request.method == 'POST':
        form = CommunityGroupForm(request.POST, request.FILES)
        if form.is_valid():
            group = form.save(commit=False)
            group.created_by = request.user
            group.save()
            
            # Người tạo tự động là Admin & Approved
            GroupMember.objects.create(
                group=group, 
                user=request.user, 
                role='admin', 
                status='approved'
            )
            messages.success(request, f"Đã tạo nhóm {group.name} thành công!")
            return redirect('community:group_detail', slug=group.slug)
    else:
        form = CommunityGroupForm()
    
    return render(request, 'community/create_group.html', {'form': form})


def group_detail(request, slug):
    """
    Chi tiết nhóm + Công cụ Admin (Duyệt bài/Duyệt mem)
    """
    group = get_object_or_404(CommunityGroup, slug=slug)
    
    # Init
    is_member = False
    is_admin = False
    membership_status = None

    if request.user.is_authenticated:
        membership = GroupMember.objects.filter(group=group, user=request.user).first()
        if membership:
            membership_status = membership.status
            # Check quyền
            if membership.status == 'approved':
                is_member = True
                if membership.role == 'admin':
                    is_admin = True
            # Admin luôn có quyền tối cao
            if membership.role == 'admin':
                is_member = True
                is_admin = True
    
    # Logic hiển thị nội dung (Privacy Check)
    show_content = True
    if group.privacy == 'private' and not is_member and not request.user.is_superuser:
        show_content = False

    # Lấy bài viết ĐÃ DUYỆT để hiển thị
    posts = []
    if show_content:
        posts = group.posts.filter(status='published').select_related('author').annotate(
            comment_count=Count('comments')
        ).order_by('-created_at')

    # --- KHU VỰC ADMIN: Lấy dữ liệu chờ duyệt ---
    pending_posts = []
    pending_members = []
    
    if is_admin:
        pending_posts = group.posts.filter(status='pending').order_by('created_at')
        pending_members = GroupMember.objects.filter(group=group, status='pending').order_by('joined_at')

    context = {
        'group': group,
        'posts': posts,
        'is_member': is_member,
        'is_admin': is_admin,
        'membership_status': membership_status,
        'show_content': show_content,
        'pending_posts': pending_posts,     # Truyền sang template để Admin duyệt
        'pending_members': pending_members, # Truyền sang template để Admin duyệt
    }
    return render(request, 'community/group_detail.html', context)


@login_required
def join_group(request, slug):
    """Xin vào nhóm -> Trạng thái Pending"""
    group = get_object_or_404(CommunityGroup, slug=slug)
    
    if GroupMember.objects.filter(group=group, user=request.user).exists():
        messages.info(request, "Bạn đã gửi yêu cầu tham gia rồi.")
    else:
        GroupMember.objects.create(
            group=group, 
            user=request.user, 
            role='member', 
            status='pending' # Chờ duyệt
        )
        messages.success(request, "Đã gửi yêu cầu tham gia! Vui lòng chờ duyệt.")
        
    return redirect('community:group_detail', slug=slug)


@login_required
def leave_group(request, slug):
    group = get_object_or_404(CommunityGroup, slug=slug)
    GroupMember.objects.filter(group=group, user=request.user).delete()
    messages.info(request, f"Bạn đã rời nhóm {group.name}.")
    return redirect('community:group_list')


# --- CÁC HÀM ADMIN DUYỆT (ACTIONS) ---

@login_required
def approve_member(request, group_slug, user_id):
    """Admin duyệt thành viên"""
    group = get_object_or_404(CommunityGroup, slug=group_slug)
    
    # Check Admin
    if not GroupMember.objects.filter(group=group, user=request.user, role='admin').exists():
        return HttpResponseForbidden("Bạn không có quyền quản trị.")
    
    member = get_object_or_404(GroupMember, group=group, user__id=user_id)
    member.status = 'approved'
    member.save()
    messages.success(request, f"Đã duyệt thành viên {member.user.username}.")
    return redirect('community:group_detail', slug=group_slug)


@login_required
def approve_group_post(request, post_id):
    """Admin duyệt bài viết"""
    post = get_object_or_404(ForumPost, pk=post_id)
    if not post.group:
        return redirect('community:dashboard')
        
    # Check Admin
    if not GroupMember.objects.filter(group=post.group, user=request.user, role='admin').exists():
        return HttpResponseForbidden("Bạn không có quyền duyệt bài.")
        
    post.status = 'published'
    post.save()
    messages.success(request, "Đã duyệt bài viết này.")
    return redirect('community:group_detail', slug=post.group.slug)


# ==============================================================================
# 4. EVENTS (SỰ KIỆN)
# ==============================================================================

def event_list(request):
    now = timezone.now()
    upcoming_events = CommunityEvent.objects.filter(start_time__gte=now).order_by('start_time')
    past_events = CommunityEvent.objects.filter(start_time__lt=now).order_by('-start_time')
    return render(request, 'community/event_list.html', {
        'upcoming_events': upcoming_events,
        'past_events': past_events
    })


def event_detail(request, pk):
    event = get_object_or_404(CommunityEvent, pk=pk)
    is_attending = False
    if request.user.is_authenticated:
        is_attending = event.attendees.filter(id=request.user.id).exists()
    return render(request, 'community/event_detail.html', {
        'event': event,
        'is_attending': is_attending,
        'is_full': event.is_full,
    })


@login_required
def register_event(request, pk):
    event = get_object_or_404(CommunityEvent, pk=pk)
    if event.attendees.filter(id=request.user.id).exists():
        event.attendees.remove(request.user)
        messages.info(request, "Đã hủy đăng ký.")
    else:
        if event.is_full:
            messages.error(request, "Sự kiện đã đủ số lượng.")
        else:
            event.attendees.add(request.user)
            messages.success(request, "Đăng ký tham gia thành công!")
    return redirect('community:event_detail', pk=pk)