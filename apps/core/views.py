# apps/core/views.py
from django.shortcuts import render
from apps.journeys.models import PatientProfile
from apps.fundraising.models import FundraisingCampaign

# ĐỔI TÊN HÀM TẠI ĐÂY
def home_view(request):
    """
    Hiển thị trang chủ với các hành trình nổi bật và chiến dịch gây quỹ đang cần giúp đỡ.
    """
    featured_journeys = PatientProfile.objects.filter(is_verified_by_admin=True, is_featured=True, privacy_level='public').order_by('-created_at')[:3]
    active_campaigns = FundraisingCampaign.objects.filter(status='active').order_by('-created_at')[:3]
    
    context = {
        'featured_journeys': featured_journeys,
        'active_campaigns': active_campaigns,
    }
    return render(request, 'core/home.html', context)