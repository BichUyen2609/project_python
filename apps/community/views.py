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

# [MỚI] Import Model Thông báo
from apps.notifications.models import Notification

# ==============================================================================
# 1. DASHBOARD & GLOBAL LISTS
# ==============================================================================

def community_dashboard(request):
    """
    Trang chủ cộng đồng.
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

    # 6. Tìm kiếm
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
            if GroupMember.objects.filter(group=post.group, user=request.user, status='approved').exists():
                has_access = True
            if request.user.is_superuser:
                has_access = True
        
        if not has_access:
            return render(request, 'community/permission_denied.html', {
                'message': 'Đây là bài viết trong Nhóm Riêng Tư. Bạn cần tham gia nhóm để xem nội dung.'
            })

    # 2. Kiểm tra trạng thái bài viết
    if post.status != 'published':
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
            parent_comment = None
            if parent_id:
                parent_comment = PostComment.objects.filter(id=parent_id).first()
                if parent_comment:
                    new_comment.parent = parent_comment
            
            new_comment.save()

            # === [THÔNG BÁO] 1. Báo cho tác giả bài viết ===
            if post.author != request.user:
                Notification.objects.create(
                    sender=request.user,
                    recipient=post.author,
                    title="Bình luận mới",
                    message=f"{request.user.last_name or request.user.username} đã bình luận về bài viết: {post.title}",
                    link=f"/community/post/{post.slug}/", # Cần đảm bảo URL này đúng trong urls.py
                    notification_type='comment'
                )

            # === [THÔNG BÁO] 2. Báo cho người được reply (nếu có) ===
            if parent_comment and parent_comment.author != request.user:
                # Tránh thông báo trùng nếu tác giả bài viết cũng là người cmt
                if parent_comment.author != post.author: 
                    Notification.objects.create(
                        sender=request.user,
                        recipient=parent_comment.author,
                        title="Phản hồi mới",
                        message=f"{request.user.last_name or request.user.username} đã trả lời bình luận của bạn.",
                        link=f"/community/post/{post.slug}/",
                        notification_type='comment'
                    )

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
    """Tạo bài viết mới."""
    initial_data = {}
    group_slug = request.GET.get('group')
    target_group = None
    
    if group_slug:
        target_group = get_object_or_404(CommunityGroup, slug=group_slug)

    if request.method == 'POST':
        form = ForumPostForm(request.POST)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            
            if target_group:
                post.group = target_group
            
            # Xử lý duyệt
            if post.group:
                is_group_admin = GroupMember.objects.filter(
                    group=post.group, user=request.user, role='admin'
                ).exists()
                
                if is_group_admin:
                    post.status = 'published'
                    msg = "Bài viết của Quản trị viên đã được đăng ngay!"
                else:
                    post.status = 'pending'
                    msg = "Bài viết đã gửi thành công! Vui lòng chờ Quản trị viên nhóm phê duyệt."
            else:
                post.status = 'published' 
                msg = "Đăng bài thảo luận thành công!"

            post.save()
            messages.success(request, msg)
            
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
        # Không cần thông báo khi unlike
    else:
        post.likes.add(request.user)
        
        # === [THÔNG BÁO] Báo cho tác giả bài viết ===
        if post.author != request.user:
            Notification.objects.create(
                sender=request.user,
                recipient=post.author,
                title="Lượt thích mới",
                message=f"{request.user.last_name or request.user.username} đã thích bài viết của bạn.",
                link=f"/community/post/{post.slug}/",
                notification_type='like'
            )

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
        
        # === [THÔNG BÁO] Báo cho người được follow ===
        Notification.objects.create(
            sender=request.user,
            recipient=target_user,
            title="Người theo dõi mới",
            message=f"{request.user.last_name or request.user.username} đã bắt đầu theo dõi bạn.",
            link=f"/users/profile/{request.user.id}/", # Cần view profile trong users app
            notification_type='follow'
        )
        
    return redirect(request.META.get('HTTP_REFERER', 'community:dashboard'))


# ==============================================================================
# 3. GROUPS (NHÓM)
# ==============================================================================

def group_list(request):
    """Danh sách nhóm"""
    groups = CommunityGroup.objects.annotate(
        num_members=Count('groupmember', filter=Q(groupmember__status='approved'))
    ).order_by('-is_official', '-num_members')
    
    my_groups = []
    if request.user.is_authenticated:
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
    """Chi tiết nhóm + Công cụ Admin"""
    group = get_object_or_404(CommunityGroup, slug=slug)
    
    is_member = False
    is_admin = False
    membership_status = None

    if request.user.is_authenticated:
        membership = GroupMember.objects.filter(group=group, user=request.user).first()
        if membership:
            membership_status = membership.status
            if membership.status == 'approved':
                is_member = True
                if membership.role == 'admin':
                    is_admin = True
            if membership.role == 'admin':
                is_member = True
                is_admin = True
    
    show_content = True
    if group.privacy == 'private' and not is_member and not request.user.is_superuser:
        show_content = False

    posts = []
    if show_content:
        posts = group.posts.filter(status='published').select_related('author').annotate(
            comment_count=Count('comments')
        ).order_by('-created_at')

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
        'pending_posts': pending_posts,
        'pending_members': pending_members,
    }
    return render(request, 'community/group_detail.html', context)


@login_required
def join_group(request, slug):
    group = get_object_or_404(CommunityGroup, slug=slug)
    
    if GroupMember.objects.filter(group=group, user=request.user).exists():
        messages.info(request, "Bạn đã gửi yêu cầu tham gia rồi.")
    else:
        GroupMember.objects.create(
            group=group, 
            user=request.user, 
            role='member', 
            status='pending' 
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
    
    if not GroupMember.objects.filter(group=group, user=request.user, role='admin').exists():
        return HttpResponseForbidden("Bạn không có quyền quản trị.")
    
    member = get_object_or_404(GroupMember, group=group, user__id=user_id)
    member.status = 'approved'
    member.save()
    
    # === [THÔNG BÁO] Báo cho thành viên được duyệt ===
    Notification.objects.create(
        sender=request.user, # Admin duyệt
        recipient=member.user, # Người được duyệt
        title="Yêu cầu tham gia nhóm được chấp nhận",
        message=f"Chào mừng bạn đến với nhóm {group.name}!",
        link=f"/community/group/{group.slug}/",
        notification_type='system'
    )

    messages.success(request, f"Đã duyệt thành viên {member.user.username}.")
    return redirect('community:group_detail', slug=group_slug)


@login_required
def approve_group_post(request, post_id):
    """Admin duyệt bài viết"""
    post = get_object_or_404(ForumPost, pk=post_id)
    if not post.group:
        return redirect('community:dashboard')
        
    if not GroupMember.objects.filter(group=post.group, user=request.user, role='admin').exists():
        return HttpResponseForbidden("Bạn không có quyền duyệt bài.")
        
    post.status = 'published'
    post.save()
    
    # === [THÔNG BÁO] Báo cho tác giả bài viết ===
    Notification.objects.create(
        sender=request.user,
        recipient=post.author,
        title="Bài viết được phê duyệt",
        message=f"Bài viết '{post.title}' của bạn trong nhóm {post.group.name} đã được đăng.",
        link=f"/community/post/{post.slug}/",
        notification_type='system'
    )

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
            
            # (Tùy chọn) Báo cho người tổ chức có người đăng ký
            if event.organizer and event.organizer != request.user:
                 Notification.objects.create(
                    sender=request.user,
                    recipient=event.organizer,
                    title="Đăng ký sự kiện mới",
                    message=f"{request.user.last_name or request.user.username} đã đăng ký tham gia sự kiện: {event.title}",
                    link=f"/community/events/{event.pk}/",
                    notification_type='system'
                )

    return redirect('community:event_detail', pk=pk)

@login_required
def create_event(request):
    """Chức năng tạo sự kiện mới."""
    user = request.user
    profile = user.profile
    
    is_admin = user.is_staff
    is_verified_expert = (profile.user_type == 'expert' and profile.verification_status == 'verified')
    
    if not (is_admin or is_verified_expert):
        messages.error(request, "Bạn không có quyền tạo sự kiện cộng đồng.")
        return redirect('community:event_list')

    if request.method == 'POST':
        form = CommunityEventForm(request.POST, request.FILES)
        if form.is_valid():
            event = form.save(commit=False)
            event.organizer = user
            event.save()
            
            event.attendees.add(user)
            
            messages.success(request, f"Đã tạo sự kiện '{event.title}' thành công!")
            return redirect('community:event_detail', pk=event.pk)
    else:
        form = CommunityEventForm()

    return render(request, 'community/create_event.html', {'form': form})