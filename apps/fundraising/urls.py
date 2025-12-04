# apps/fundraising/urls.py
from django.urls import path
from . import views
from .views import CampaignListView, create_expense_request, DonorHistoryView

app_name = 'fundraising'

urlpatterns = [
    # 1. PUBLIC
    path('', CampaignListView.as_view(), name='campaign_list'),
    path('<int:pk>/', views.campaign_detail_view, name='campaign_detail'),
    path('<int:pk>/statement/', views.campaign_bank_statement_view, name='campaign_statement'),

    # 2. CREATE CAMPAIGN
    path('create/step1/<int:journey_pk>/', views.create_campaign_step1, name='create_campaign_step1'),
    path('create/step2/<int:journey_pk>/', views.create_campaign_step2, name='create_campaign_step2'),
    path('create/step3/<int:journey_pk>/', views.create_campaign_step3, name='create_campaign_step3'),
    path('create/confirmation/<int:journey_pk>/', views.create_campaign_confirmation, name='create_campaign_confirmation'),

    # 3. MANAGEMENT
    path('<int:pk>/update/', views.campaign_update_view, name='campaign_update'),
    path('<int:pk>/post-news/', views.post_campaign_news, name='post_campaign_news'),
    path('<int:pk>/upload-verification/', views.upload_verification_document, name='upload_verification_document'),

    # 4. DONATION & PAYMENT (REAL-TIME FLOW)
    path('<int:pk>/donate/', views.donate_view, name='donate'),
    
    # Trang hiển thị QR Code để user quét
    path('payment/gateway/<str:order_id>/', views.payment_gateway_view, name='payment_gateway'),
    
    # API Webhook (Casso/SePay gọi vào đây - KHÔNG CẦN LOGIN)
    path('webhook/casso-handler/', views.casso_webhook_view, name='casso_webhook'),
    
    # API Polling (Frontend gọi vào đây để check trạng thái)
    path('api/check-order-status/<str:order_id>/', views.check_order_status_api, name='check_order_status'),

    # Trang kết quả
    path('donate/success/<str:order_id>/', views.donation_success_view, name='donation_success'),

    path('campaign/<int:pk>/request-payout/', create_expense_request, name='create_expense_request'),

    path('history/', DonorHistoryView.as_view(), name='donor_history'),
]