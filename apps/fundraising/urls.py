from django.urls import path
from . import views

app_name = 'fundraising'

urlpatterns = [
    # ========================================================
    # 1. PUBLIC VIEWS (Ai cũng xem được)
    # ========================================================
    path('', views.campaign_list_view, name='campaign_list'),
    path('<int:pk>/', views.campaign_detail_view, name='campaign_detail'),
    
    # [NEW] Đường dẫn xem Sao kê minh bạch (Mô phỏng Open Banking)
    path('<int:pk>/statement/', views.campaign_bank_statement_view, name='campaign_statement'),

    # ========================================================
    # 2. CREATE CAMPAIGN WIZARD (Quy trình tạo 4 bước)
    # ========================================================
    path('create/step1/<int:journey_pk>/', views.create_campaign_step1, name='create_campaign_step1'),
    path('create/step2/<int:journey_pk>/', views.create_campaign_step2, name='create_campaign_step2'),
    path('create/step3/<int:journey_pk>/', views.create_campaign_step3, name='create_campaign_step3'),
    path('create/confirmation/<int:journey_pk>/', views.create_campaign_confirmation, name='create_campaign_confirmation'),

    # ========================================================
    # 3. MANAGEMENT (Chủ chiến dịch quản lý)
    # ========================================================
    path('<int:pk>/update/', views.campaign_update_view, name='campaign_update'),
    path('<int:pk>/post-news/', views.post_campaign_news, name='post_campaign_news'),
    path('<int:pk>/upload-verification/', views.upload_verification_document, name='upload_verification_document'),

    # ========================================================
    # 4. DONATION & PAYMENT (Thanh toán)
    # ========================================================
    path('<int:pk>/donate/', views.donate_view, name='donate'),
    path('<int:pk>/donate/success/', views.donation_success_view, name='donation_success'),
    
    # Trang giả lập cổng thanh toán (Momo/ZaloPay Simulation)
    path('payment/simulation/<str:order_id>/', views.payment_simulation_view, name='payment_simulation'),
]