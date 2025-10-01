# apps/fundraising/urls.py
from django.urls import path
from . import views

app_name = 'fundraising'

urlpatterns = [
    # Trang danh sách tất cả các chiến dịch
    path('', views.campaign_list_view, name='campaign_list'),
    
    # Trang để tạo một chiến dịch mới
    path('create/', views.create_campaign_view, name='create_campaign'),
]