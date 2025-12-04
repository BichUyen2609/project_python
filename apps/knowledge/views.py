from django.shortcuts import render, get_object_or_404, redirect
from django.db.models import Q, Count
from django.db.models import Sum
from django.core.paginator import Paginator
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import KnowledgeCategory, KnowledgeArticle, KnowledgeVideo, QuickLink

from .forms import KnowledgeArticleForm, KnowledgeVideoForm

def knowledge_dashboard(request):
    """
    Trang chủ Ngân hàng Kiến thức
    """
    # 1. Lấy danh sách Danh mục (Kèm đếm số bài viết trong mỗi danh mục)
    categories = KnowledgeCategory.objects.annotate(
        article_count=Count('articles', filter=Q(articles__status='published'))
    ).order_by('order', 'name')

    # 2. Lấy bài viết nổi bật (Featured)
    featured_articles = KnowledgeArticle.objects.filter(
        status='published', 
        is_featured=True
    ).select_related('category', 'author').order_by('-created_at')[:5]

    # 3. Lấy Video mới nhất
    recent_videos = KnowledgeVideo.objects.all().order_by('-created_at')[:4]

    # 4. Lấy Liên kết nhanh (Sidebar)
    quick_links = QuickLink.objects.filter(is_active=True).order_by('order')

    # 5. Chức năng Tìm kiếm
    query = request.GET.get('q')
    search_results = None
    
    if query:
        # Tìm trong Bài viết
        articles = KnowledgeArticle.objects.filter(
            status='published'
        ).filter(
            Q(title__icontains=query) | 
            Q(content__icontains=query) |
            Q(tags__icontains=query)
        ).distinct()
        
        # Tìm trong Video
        videos = KnowledgeVideo.objects.filter(
            Q(title__icontains=query) |
            Q(speaker__icontains=query)
        ).distinct()
        
        search_results = {
            'articles': articles,
            'videos': videos,
            'count': articles.count() + videos.count()
        }

    context = {
        'categories': categories,
        'featured_articles': featured_articles,
        'recent_videos': recent_videos,
        'quick_links': quick_links,
        'search_results': search_results,
        'query': query
    }
    return render(request, 'knowledge/dashboard.html', context)


def article_detail(request, slug):
    """
    Xem chi tiết bài viết
    """
    article = get_object_or_404(KnowledgeArticle, slug=slug)

    # Kiểm tra quyền xem (Nếu bài nháp thì chỉ tác giả hoặc admin mới xem được)
    if article.status != 'published':
        if not request.user.is_staff and request.user != article.author:
            return render(request, '404.html') # Hoặc redirect về dashboard

    # Tăng lượt xem (Sử dụng session để tránh F5 tăng view liên tục)
    session_key = f'viewed_article_{article.id}'
    if not request.session.get(session_key, False):
        article.views += 1
        article.save()
        request.session[session_key] = True

    # Bài viết liên quan (Cùng danh mục, trừ bài hiện tại)
    related_articles = KnowledgeArticle.objects.filter(
        status='published',
        category=article.category
    ).exclude(id=article.id).order_by('-created_at')[:3]

    # Liên kết nhanh cho sidebar
    quick_links = QuickLink.objects.filter(is_active=True).order_by('order')

    context = {
        'article': article,
        'related_articles': related_articles,
        'quick_links': quick_links,
    }
    return render(request, 'knowledge/article_detail.html', context)


def category_detail(request, slug):
    """
    Danh sách bài viết thuộc một Danh mục cụ thể (VD: Dinh dưỡng)
    """
    category = get_object_or_404(KnowledgeCategory, slug=slug)
    
    # Lấy bài viết của danh mục này
    article_list = KnowledgeArticle.objects.filter(
        category=category,
        status='published'
    ).select_related('author').order_by('-created_at')

    # Phân trang (10 bài/trang)
    paginator = Paginator(article_list, 10)
    page_number = request.GET.get('page')
    articles = paginator.get_page(page_number)

    # Lấy video thuộc danh mục này (nếu có)
    videos = KnowledgeVideo.objects.filter(category=category).order_by('-created_at')[:4]

    context = {
        'category': category,
        'articles': articles,
        'videos': videos
    }
    return render(request, 'knowledge/category_detail.html', context)


def video_detail(request, slug):
    """
    Xem chi tiết Video
    """
    video = get_object_or_404(KnowledgeVideo, slug=slug)

    # Tăng view
    session_key = f'viewed_video_{video.id}'
    if not request.session.get(session_key, False):
        video.views += 1
        video.save()
        request.session[session_key] = True

    # Video khác
    other_videos = KnowledgeVideo.objects.exclude(id=video.id).order_by('-created_at')[:4]

    context = {
        'video': video,
        'other_videos': other_videos
    }
    return render(request, 'knowledge/video_detail.html', context)
@login_required
def create_article(request):
    """
    Chức năng: Chuyên gia/Admin đăng bài viết mới.
    LOGIC: CHỈ CHO PHÉP ĐĂNG NẾU TRẠNG THÁI PROFILE LÀ 'VERIFIED'
    """
    user = request.user
    profile = user.profile
    
    # 1. Kiểm tra quyền hạn cơ bản (Expert/Staff)
    is_authorized_type = (profile.user_type == 'expert' or user.is_staff)
    
    # 2. Kiểm tra trạng thái xác thực (Chỉ cho phép nếu Verified)
    is_verified = (profile.verification_status == 'verified' or user.is_staff)

    if not is_authorized_type:
        messages.error(request, "Bạn không có quyền đăng bài viết kiến thức.")
        return redirect('knowledge:dashboard')
    
    if is_authorized_type and not is_verified:
        # Nếu là Expert, nhưng chưa được xác thực
        messages.warning(request, "Bạn cần hoàn tất hồ sơ và được Admin xác thực để có quyền xuất bản.")
        return redirect('users:dashboard') # Chuyển về Dashboard để gửi hồ sơ

    # 3. Xử lý Form (Chỉ chạy nếu đủ quyền)
    if request.method == 'POST':
        form = KnowledgeArticleForm(request.POST, request.FILES)
        if form.is_valid():
            article = form.save(commit=False)
            article.author = user
            article.status = 'published' # Đã verified, nên publish luôn
            article.save()
            messages.success(request, "Đã đăng bài viết thành công!")
            return redirect('knowledge:article_detail', slug=article.slug)
    else:
        form = KnowledgeArticleForm()

    return render(request, 'knowledge/create_article.html', {'form': form})

# -----------------------------------------------------
# [NEW] View quản lý bài viết của riêng Bác sĩ
# -----------------------------------------------------
@login_required
def manage_articles(request):
    """
    Trang quản lý các bài viết đã đăng/đang nháp của tác giả (Expert/Staff).
    """
    user = request.user
    if user.profile.user_type not in ['expert', 'admin'] and not user.is_staff:
        return redirect('knowledge:dashboard')

    articles = user.knowledge_articles.all().order_by('-created_at')
    
    context = {
        'articles': articles,
        'draft_count': articles.filter(status='draft').count(),
        'published_count': articles.filter(status='published').count(),
        'total_views': articles.aggregate(Sum('views'))['views__sum'] or 0,
    }
    return render(request, 'knowledge/manage_articles.html', context)

@login_required
def edit_article(request, slug):
    article = get_object_or_404(KnowledgeArticle, slug=slug)

    # Kiểm tra quyền: Chỉ tác giả mới được sửa
    if article.author != request.user:
        messages.error(request, "Bạn không có quyền chỉnh sửa bài viết này.")
        return redirect('knowledge:dashboard')

    if request.method == 'POST':
        form = KnowledgeArticleForm(request.POST, request.FILES, instance=article)
        if form.is_valid():
            # Nếu sửa bài, có thể muốn set lại trạng thái là draft để review lại? 
            # Hoặc giữ nguyên. Ở đây mình giữ nguyên trạng thái cũ.
            form.save()
            messages.success(request, "Cập nhật bài viết thành công!")
            return redirect('knowledge:article_detail', slug=article.slug)
    else:
        form = KnowledgeArticleForm(instance=article)

    return render(request, 'knowledge/edit_article.html', {
        'form': form, 
        'article': article
    })

# 2. VIEW XÓA BÀI VIẾT
@login_required
def delete_article(request, slug):
    article = get_object_or_404(KnowledgeArticle, slug=slug)

    # Kiểm tra quyền
    if article.author != request.user:
        messages.error(request, "Bạn không có quyền xóa bài viết này.")
        return redirect('knowledge:dashboard')

    if request.method == 'POST':
        article.delete()
        messages.success(request, "Đã xóa bài viết.")
        return redirect('users:dashboard') # Xóa xong quay về dashboard

    return render(request, 'knowledge/article_confirm_delete.html', {'article': article})

@login_required
def create_video(request):
    """
    Chức năng: Chuyên gia/Admin đăng Video mới.
    """
    user = request.user
    
    # Kiểm tra profile có tồn tại không để tránh lỗi
    if not hasattr(user, 'profile'):
        messages.error(request, "Tài khoản lỗi thông tin hồ sơ.")
        return redirect('home')

    profile = user.profile
    
    # 1. Kiểm tra quyền hạn (Expert/Staff) và trạng thái Verified
    is_expert = (profile.user_type == 'expert')
    is_verified = (profile.verification_status == 'verified')
    is_admin = user.is_staff

    # Chỉ cho phép: Admin HOẶC (Expert ĐÃ xác thực)
    allow_access = is_admin or (is_expert and is_verified)

    if not allow_access:
        if is_expert and not is_verified:
             messages.warning(request, "Tài khoản chuyên gia của bạn chưa được xác thực.")
        else:
             messages.error(request, "Bạn không có quyền đăng video.")
        return redirect('knowledge:dashboard')

    # 2. Xử lý Form
    if request.method == 'POST':
        form = KnowledgeVideoForm(request.POST, request.FILES)
        if form.is_valid():
            video = form.save(commit=False)
            video.author = user  # Gán tác giả là người đang login
            
            # Nếu người dùng để trống tên diễn giả, tự điền tên user
            if not video.speaker:
                video.speaker = user.get_full_name() or user.username
                
            video.save()
            messages.success(request, "Đã đăng video thành công!")
            return redirect('knowledge:video_detail', slug=video.slug)
    else:
        # Tự động điền tên diễn giả vào form lúc mở lên
        initial_data = {'speaker': user.get_full_name()}
        form = KnowledgeVideoForm(initial=initial_data)

    return render(request, 'knowledge/create_video.html', {'form': form})

@login_required
def manage_videos(request):
    """
    Trang quản lý các Video của riêng Bác sĩ.
    """
    user = request.user
    
    # Kiểm tra quyền
    if not user.is_staff and getattr(user.profile, 'user_type', '') != 'expert':
         return redirect('knowledge:dashboard')

    # Lấy video của chính user đó
    videos = KnowledgeVideo.objects.filter(author=user).order_by('-created_at')
    
    context = {
        'videos': videos,
        'total_views': videos.aggregate(Sum('views'))['views__sum'] or 0,
    }
    return render(request, 'knowledge/manage_videos.html', context)

@login_required
def delete_video(request, slug):
    """
    Xóa Video (Chỉ tác giả mới được xóa)
    """
    video = get_object_or_404(KnowledgeVideo, slug=slug)

    # Kiểm tra quyền chính chủ
    if video.author != request.user and not request.user.is_superuser:
        messages.error(request, "Bạn không có quyền xóa video này.")
        return redirect('knowledge:manage_videos')

    if request.method == 'POST':
        video.delete()
        messages.success(request, "Đã xóa video.")
        return redirect('knowledge:manage_videos')

    return render(request, 'knowledge/video_confirm_delete.html', {'video': video})

@login_required
def edit_video(request, slug):
    """
    Chỉnh sửa thông tin Video
    """
    video = get_object_or_404(KnowledgeVideo, slug=slug)

    # 1. Kiểm tra quyền (Chỉ tác giả hoặc Admin mới được sửa)
    if video.author != request.user and not request.user.is_staff:
        messages.error(request, "Bạn không có quyền chỉnh sửa video này.")
        return redirect('knowledge:manage_videos')

    # 2. Xử lý Form
    if request.method == 'POST':
        # instance=video là để điền sẵn dữ liệu cũ vào form
        form = KnowledgeVideoForm(request.POST, request.FILES, instance=video)
        if form.is_valid():
            form.save()
            messages.success(request, "Cập nhật video thành công!")
            return redirect('knowledge:manage_videos')
    else:
        form = KnowledgeVideoForm(instance=video)

    return render(request, 'knowledge/edit_video.html', {'form': form, 'video': video})