from django.urls import path
from . import views

app_name = 'community'

urlpatterns = [
    # --- DASHBOARD ---
    path('', views.community_dashboard, name='dashboard'),

    # --- CHỦ ĐỀ (TOPICS) [MỚI] ---
    # Xem danh sách bài viết thuộc một chủ đề cụ thể (VD: Kinh nghiệm, Hỏi đáp...)
    path('topic/<slug:slug>/', views.topic_detail, name='topic_detail'),

    # --- NHÓM (GROUPS) ---
    path('groups/', views.group_list, name='group_list'),
    
    # [QUAN TRỌNG] URL 'create' phải đặt TRƯỚC URL 'detail' để tránh lỗi
    path('groups/create/', views.create_group, name='create_group'), 
    
    path('groups/<slug:slug>/', views.group_detail, name='group_detail'),
    path('groups/<slug:slug>/join/', views.join_group, name='join_group'),
    path('groups/<slug:slug>/leave/', views.leave_group, name='leave_group'),

    # --- GROUP ADMIN ACTIONS (DUYỆT) [MỚI] ---
    # URL để Admin nhóm duyệt thành viên
    path('groups/<slug:group_slug>/approve-member/<int:user_id>/', views.approve_member, name='approve_member'),
    
    # URL để Admin nhóm duyệt bài viết
    path('group-post/<int:post_id>/approve/', views.approve_group_post, name='approve_group_post'),

    # --- SỰ KIỆN (EVENTS) ---
    path('events/', views.event_list, name='event_list'),
    path('events/create/', views.create_event, name='create_event'),
    path('events/<int:pk>/', views.event_detail, name='event_detail'),
    path('events/<int:pk>/register/', views.register_event, name='register_event'),

    # --- BÀI VIẾT (POSTS) ---
    path('post/create/', views.create_post, name='create_post'),
    path('post/<slug:slug>/', views.post_detail, name='post_detail'),
    path('post/<slug:slug>/like/', views.toggle_like, name='toggle_like'),
    path('post/<slug:slug>/edit/', views.edit_post, name='edit_post'),
    path('post/<slug:slug>/delete/', views.delete_post, name='delete_post'),
    path('comment/<int:pk>/edit/', views.edit_comment, name='edit_comment'),
    path('comment/<int:pk>/delete/', views.delete_comment, name='delete_comment'),

    # --- TƯƠNG TÁC (INTERACTIONS) ---
    path('u/<str:username>/follow/', views.toggle_follow, name='toggle_follow'),

]