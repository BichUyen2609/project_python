from django.shortcuts import render, get_object_or_404, redirect
from django.db.models import Q, Count
from django.core.paginator import Paginator
from .models import KnowledgeCategory, KnowledgeArticle, KnowledgeVideo, QuickLink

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