# apps/journeys/urls.py
from django.urls import path
from . import views

app_name = 'journeys'

urlpatterns = [
    path('', views.journey_list_view, name='journey_list'),
    path('<int:pk>/', views.journey_detail_view, name='journey_detail'),
    path('detail/<int:pk>/', views.journey_detail_view, name='journey_detail_old'), # Link dự phòng (để fix lỗi 404 cũ)
    path('create/step1/', views.create_profile_step1, name='create_profile_step1'),
    path('create/step2/', views.create_profile_step2, name='create_profile_step2'),
    path('create/step3/', views.create_profile_step3, name='create_profile_step3'),
    path('create/confirmation/', views.create_profile_confirmation, name='create_profile_confirmation'),
    path('pending-approval/', views.pending_approval_view, name='pending_approval'),
    path('<int:pk>/update/', views.journey_update_view, name='journey_update'),
    path('follow/<int:pk>/', views.toggle_follow_journey, name='journey_follow'),
]