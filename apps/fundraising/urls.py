# apps/fundraising/urls.py
from django.urls import path
from . import views

app_name = 'fundraising'

urlpatterns = [
    # Trang danh sách tất cả các chiến dịch
    path('', views.campaign_list_view, name='campaign_list'),

    # Luồng tạo chiến dịch mới, bắt đầu bằng ID của hành trình
    path('journey/<int:journey_pk>/create/step-1/', views.create_campaign_step1, name='create_campaign_step1'),
    path('journey/<int:journey_pk>/create/step-2/', views.create_campaign_step2, name='create_campaign_step2'),
    path('journey/<int:journey_pk>/create/step-3/', views.create_campaign_step3, name='create_campaign_step3'),
    path('journey/<int:journey_pk>/create/confirmation/', views.create_campaign_confirmation, name='create_campaign_confirmation'),
]