from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.contrib import messages
from .models import ForumTopic, ForumPost, CommunityEvent, PostComment
# [FIX] Đổi import CommentForm thành PostCommentForm
from .forms import ForumPostForm, PostCommentForm 
from django.contrib.auth.models import User

def community_dashboard(request):
    """Trang chủ cộng đồng với SỐ LIỆU THẬT"""
    
    # 1. Lấy danh sách Topic + Đếm số bài viết thật trong từng topic
    topics = ForumTopic.objects.annotate(post_count=Count('posts'))
    
    # 2. Lấy bài viết mới nhất + Đếm comment thật
    recent_posts = ForumPost.objects.select_related('author', 'topic').annotate(
        comment_count=Count('comments')
    ).order_by('-created_at')[:10]
    
    # 3. Lọc tìm kiếm (nếu có)
    query = request.GET.get('q')
    if query:
        recent_posts = recent_posts.filter(Q(title__icontains=query) | Q(content__icontains=query))

    # 4. Lấy sự kiện thật từ Database (chỉ lấy sự kiện tương lai)
    # Lưu ý: Bạn cần import timezone để so sánh ngày
    from django.utils import timezone
    upcoming_events = CommunityEvent.objects.filter(start_time__gte=timezone.now()).order_by('start_time')[:3]
    
    # 5. Thống kê SỐ LIỆU THẬT
    total_posts = ForumPost.objects.count()
    total_members = User.objects.count() # Đếm tổng số user đã đăng ký hệ thống
    
    # (Tùy chọn) Đếm hoạt động hôm nay: Bài viết + Comment tạo trong 24h qua
    today = timezone.now().date()
    posts_today = ForumPost.objects.filter(created_at__date=today).count()
    comments_today = PostComment.objects.filter(created_at__date=today).count()
    activity_today = posts_today + comments_today
    
    context = {
        'topics': topics,
        'recent_posts': recent_posts,
        'upcoming_events': upcoming_events,
        'total_posts': total_posts,
        'total_members': total_members,
        'activity_today': activity_today, # Số liệu hoạt động thật
    }
    return render(request, 'community/dashboard.html', context)

def post_detail(request, pk):
    """Chi tiết bài viết & Bình luận"""
    post = get_object_or_404(ForumPost, pk=pk)
    
    # Tăng view
    post.views += 1
    post.save()
    
    comments = post.comments.select_related('author').all()
    
    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect('users:login')
            
        # [FIX] Dùng PostCommentForm thay vì CommentForm
        form = PostCommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.post = post
            comment.author = request.user
            comment.save()
            return redirect('community:post_detail', pk=pk)
    else:
        # [FIX] Dùng PostCommentForm
        form = PostCommentForm()
        
    return render(request, 'community/post_detail.html', {'post': post, 'comments': comments, 'form': form})

@login_required
def create_post(request):
    """Tạo bài viết mới"""
    if request.method == 'POST':
        form = ForumPostForm(request.POST)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.save()
            messages.success(request, "Đăng bài thành công!")
            return redirect('community:dashboard')
    else:
        form = ForumPostForm()
    
    return render(request, 'community/create_post.html', {'form': form})