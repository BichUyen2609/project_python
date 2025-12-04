from django.urls import path
from . import views

app_name = 'manager'

urlpatterns = [
    # --- DASHBOARD ---
    path('', views.AdminDashboardView.as_view(), name='dashboard'),

    # ==========================================================================
    # 1. CỘNG ĐỒNG (COMMUNITY)
    # ==========================================================================
    # Topics
    path('community/topics/', views.TopicListView.as_view(), name='topic_list'),
    path('community/topics/add/', views.TopicCreateView.as_view(), name='topic_add'),
    path('community/topics/<int:pk>/edit/', views.TopicUpdateView.as_view(), name='topic_edit'),
    path('community/topics/<int:pk>/delete/', views.TopicDeleteView.as_view(), name='topic_delete'),

    # Events
    path('community/events/', views.EventListView.as_view(), name='event_list'),
    path('community/events/add/', views.EventCreateView.as_view(), name='event_add'),
    path('community/events/<int:pk>/edit/', views.EventUpdateView.as_view(), name='event_edit'),
    path('community/events/<int:pk>/delete/', views.EventDeleteView.as_view(), name='event_delete'),

    # Groups
    # Lưu ý: Trong views.py bạn đặt là CommunityGroupListView
    path('community/groups/', views.CommunityGroupListView.as_view(), name='group_list'), 
    path('community/groups/add/', views.GroupCreateView.as_view(), name='group_add'),
    path('community/groups/<int:pk>/edit/', views.GroupUpdateView.as_view(), name='group_edit'),
    path('community/groups/<int:pk>/delete/', views.GroupDeleteView.as_view(), name='group_delete'),
    # Quản lý thành viên chờ duyệt
    path('community/groups/<int:pk>/members/pending/', views.GroupMemberPendingListView.as_view(), name='group_members_pending'),
    # Hành động duyệt/từ chối/chặn
    path('community/groups/member/<int:pk>/action/<str:action>/', views.group_member_action, name='group_member_action'),

    # Posts (Bài viết)
    path('community/posts/', views.PostListView.as_view(), name='post_list'),
    path('community/posts/pending/', views.PostListView.as_view(), {'status': 'pending'}, name='community_pending_posts'), # Alias cho sidebar
    path('community/posts/<int:pk>/delete/', views.PostDeleteView.as_view(), name='post_delete'),
    path('community/posts/<int:pk>/action/<str:action>/', views.approve_reject_post, name='post_action'),
    # Thêm URL cho hành động Ghim/Bỏ ghim
    path('community/posts/<int:pk>/pin/<str:action>/', views.post_pin_action, name='post_pin_action'),

    # Comments & Follows
    path('community/comments/', views.CommentManagerView.as_view(), name='comment_list'),
    path('community/comments/<int:pk>/delete/', views.delete_comment, name='comment_delete'),
    path('community/follows/', views.UserFollowManagerView.as_view(), name='follow_list'),

    # ==========================================================================
    # 2. GÂY QUỸ (FUNDRAISING)
    # ==========================================================================
    # Campaigns
    path('fundraising/campaigns/', views.CampaignListView.as_view(), name='campaign_list'),
    # Tạo alias cho sidebar gọi 'campaign_pending' trỏ về list kèm query
    path('fundraising/campaigns/pending/', views.CampaignListView.as_view(), name='campaign_pending'), 
    path('fundraising/campaigns/<int:pk>/edit/', views.CampaignUpdateView.as_view(), name='campaign_edit'),
    path('fundraising/campaigns/<int:pk>/action/', views.approve_reject_campaign, name='campaign_action'),

    # Expenses (Chi tiêu & Giải ngân)
    path('fundraising/expenses/', views.ExpenseListView.as_view(), name='expense_list'),
    path('fundraising/expenses/add/', views.ExpenseCreateView.as_view(), name='expense_add'),
    path('fundraising/expenses/<int:pk>/edit/', views.ExpenseUpdateView.as_view(), name='expense_edit'),
    path('fundraising/expenses/<int:pk>/delete/', views.ExpenseDeleteView.as_view(), name='expense_delete'),
    path('fundraising/expenses/<int:pk>/verify/', views.verify_expense_action, name='expense_verify'),
    path('fundraising/expenses/<int:pk>/payout/', views.approve_payout_action, name='expense_payout'),

    # Donations
    path('fundraising/donations/', views.donation_history_view, name='donation_list'),
    path('fundraising/donations/history/', views.donation_history_view, name='donation_history'), # Alias cho sidebar

    # ==========================================================================
    # 3. HỆ THỐNG & KIẾN THỨC (KNOWLEDGE)
    # ==========================================================================
    # Dashboard Knowledge (Sidebar gọi cái này, nhưng views.py bạn gửi thiếu KnowledgeDashboardView)
    # Nên tạm thời trỏ về Article List để không lỗi
    path('knowledge/dashboard/', views.ArticleListView.as_view(), name='knowledge_dashboard'),

    # Categories
    path('knowledge/categories/', views.CategoryListView.as_view(), name='category_list'),
    path('knowledge/categories/add/', views.CategoryCreateView.as_view(), name='category_add'),
    path('knowledge/categories/<int:pk>/edit/', views.CategoryUpdateView.as_view(), name='category_edit'),
    path('knowledge/categories/<int:pk>/delete/', views.CategoryDeleteView.as_view(), name='category_delete'),

    # Articles
    path('knowledge/articles/', views.ArticleListView.as_view(), name='article_list'),
    path('knowledge/articles/add/', views.ArticleCreateView.as_view(), name='article_add'),
    path('knowledge/articles/<int:pk>/edit/', views.ArticleUpdateView.as_view(), name='article_edit'),
    path('knowledge/articles/<int:pk>/delete/', views.ArticleDeleteView.as_view(), name='article_delete'),
    path('knowledge/articles/<int:pk>/toggle/', views.toggle_article_status, name='article_toggle'),
    path('knowledge/articles/<int:pk>/feature/', views.toggle_article_featured, name='article_feature'),

    # Videos
    path('knowledge/videos/', views.VideoListView.as_view(), name='video_list'),
    path('knowledge/videos/add/', views.VideoCreateView.as_view(), name='video_add'),
    path('knowledge/videos/<int:pk>/edit/', views.VideoUpdateView.as_view(), name='video_edit'),
    path('knowledge/videos/<int:pk>/delete/', views.VideoDeleteView.as_view(), name='video_delete'),

    # ==========================================================================
    # 4. NGƯỜI DÙNG & HÀNH TRÌNH (USERS & JOURNEYS)
    # ==========================================================================
    # Users
    path('users/', views.UserListView.as_view(), name='user_list'),
    path('users/<int:pk>/edit/', views.UserUpdateView.as_view(), name='user_edit'),
    path('users/<int:pk>/delete/', views.UserDeleteView.as_view(), name='user_delete'),
    path('users/<int:pk>/verify/<str:action>/', views.verify_expert_action, name='user_verify_action'),

    # Profiles (Hồ sơ bệnh nhi)
    path('journeys/profiles/', views.PatientProfileManagerView.as_view(), name='journey_profile_list'),
    path('journeys/profiles/<int:pk>/delete/', views.PatientProfileDeleteView.as_view(), name='profile_delete'),
    path('journeys/profiles/<int:pk>/action/<str:action>/', views.approve_reject_profile, name='profile_action'),
    path('journeys/profiles/<int:pk>/toggle-featured/', views.toggle_featured_profile, name='profile_toggle_featured'),

    # Journal Entries (Nhật ký)
    path('journeys/entries/', views.JournalEntryManagerView.as_view(), name='journey_journal_list'),
    path('journeys/entries/<int:pk>/delete/', views.delete_journal_entry, name='journal_delete'),
     path('journeys/entries/<int:pk>/milestone/', views.toggle_journal_milestone, name='journal_toggle_milestone'),

    # ==========================================================================
    # 5. THÔNG BÁO (NOTIFICATIONS)
    # ==========================================================================
    path('notifications/', views.NotificationManagerView.as_view(), name='notification_list'),
    path('notifications/<int:pk>/action/<str:action>/', views.notification_action, name='notification_action'),
    path('notifications/mark-all-read/', views.notification_mark_all_read, name='notification_mark_all_read'),
]