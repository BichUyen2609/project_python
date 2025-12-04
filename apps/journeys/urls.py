# apps/journeys/urls.py
from django.urls import path
from . import views
from .views import JourneyListView

app_name = 'journeys'

urlpatterns = [
    path('', JourneyListView.as_view(), name='journey_list'),
    path('<int:pk>/', views.journey_detail_view, name='journey_detail'),
    path('detail/<int:pk>/', views.journey_detail_view, name='journey_detail_old'), # Link dự phòng (để fix lỗi 404 cũ)
    path('create/step1/', views.create_profile_step1, name='create_profile_step1'),
    path('create/step2/', views.create_profile_step2, name='create_profile_step2'),
    path('create/step3/', views.create_profile_step3, name='create_profile_step3'),
    path('create/confirmation/', views.create_profile_confirmation, name='create_profile_confirmation'),
    path('pending-approval/', views.pending_approval_view, name='pending_approval'),
    path('<int:pk>/update/', views.journey_update_view, name='journey_update'),
    path('follow/<int:pk>/', views.toggle_follow_journey, name='journey_follow'),
    # [MỚI] CRUD BÀI ĐĂNG (JOURNAL ENTRY)
    path('entry/<int:pk>/edit/', views.edit_journal_entry, name='edit_journal_entry'),
    path('entry/<int:pk>/delete/', views.delete_journal_entry, name='delete_journal_entry'),

    # [MỚI] CRUD BÌNH LUẬN (COMMENT)
    path('comment/<int:pk>/delete/', views.delete_comment, name='delete_comment'),
    path('comment/<int:pk>/edit/', views.edit_comment, name='edit_comment'),   # <--- MỚI
]