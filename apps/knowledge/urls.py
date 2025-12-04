from django.urls import path
from . import views

app_name = 'knowledge'

urlpatterns = [
    # Trang chủ kiến thức
    path('', views.knowledge_dashboard, name='dashboard'),
    # Tạo bài viết kiến thức mới (Chỉ dành cho Chuyên gia đã xác thực)
    path('article/create/', views.create_article, name='create_article'),
    # Chi tiết bài viết (Sử dụng slug)
    path('article/<slug:slug>/', views.article_detail, name='article_detail'),

    # Chi tiết danh mục (Lọc bài viết theo chủ đề)
    path('category/<slug:slug>/', views.category_detail, name='category_detail'),

    # Chi tiết Video
    path('video/<slug:slug>/', views.video_detail, name='video_detail'),

    path('article/<slug:slug>/edit/', views.edit_article, name='edit_article'),
    
    # URL Xóa bài
    path('article/<slug:slug>/delete/', views.delete_article, name='delete_article'),

    path('create-video/', views.create_video, name='create_video'),
    path('manage-videos/', views.manage_videos, name='manage_videos'),
    path('video/<slug:slug>/delete/', views.delete_video, name='delete_video'),
    path('manage-articles/', views.manage_articles, name='manage_articles'),
    path('video/<slug:slug>/edit/', views.edit_video, name='edit_video'),
]