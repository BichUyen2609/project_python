from django.urls import path
from . import views

app_name = 'knowledge'

urlpatterns = [
    # Trang chủ kiến thức
    path('', views.knowledge_dashboard, name='dashboard'),

    # Chi tiết bài viết (Sử dụng slug)
    path('article/<slug:slug>/', views.article_detail, name='article_detail'),

    # Chi tiết danh mục (Lọc bài viết theo chủ đề)
    path('category/<slug:slug>/', views.category_detail, name='category_detail'),

    # Chi tiết Video
    path('video/<slug:slug>/', views.video_detail, name='video_detail'),
]