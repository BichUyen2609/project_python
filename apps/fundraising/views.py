# apps/fundraising/views.py
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Sum, Count

from .models import FundraisingCampaign, Donation
from .forms import FundraisingCampaignForm

def campaign_list_view(request):
    """
    Hiển thị trang Gây quỹ tổng hợp.
    """
    # Lấy các chiến dịch đang hoạt động
    active_campaigns = FundraisingCampaign.objects.filter(status='active').order_by('-created_at')[:3]
    
    # Lấy các câu chuyện thành công
    successful_campaigns = FundraisingCampaign.objects.filter(status='completed').order_by('-created_at')[:3]

    # Tính toán các số liệu tổng quan
    total_raised = FundraisingCampaign.objects.filter(status__in=['completed', 'goal_reached']).aggregate(total=Sum('current_amount'))['total'] or 0
    total_donors = Donation.objects.values('donor').distinct().count()
    total_successful_campaigns = successful_campaigns.count()
    
    context = {
        'active_campaigns': active_campaigns,
        'successful_campaigns': successful_campaigns,
        'total_raised': total_raised,
        'total_donors': total_donors,
        'total_successful_campaigns': total_successful_campaigns,
    }
    return render(request, 'fundraising/campaign_list.html', context)


@login_required
def create_campaign_view(request):
    """
    Xử lý việc tạo một chiến dịch gây quỹ mới.
    """
    user = request.user
    
    # Kiểm tra điều kiện: Phải là user 'family' và phải có hồ sơ bệnh nhi
    if not (user.profile.user_type == 'family' and hasattr(user, 'patient_profile')):
        messages.error(request, "Chỉ tài khoản gia đình đã có hành trình mới có thể tạo chiến dịch.")
        return redirect('fundraising:campaign_list')

    # LOGIC QUAN TRỌNG: Kiểm tra xem người dùng có chiến dịch nào đang "chạy" không
    # (chưa hoàn thành hoặc chưa đóng)
    existing_campaigns = FundraisingCampaign.objects.filter(
        profile=user.patient_profile
    ).exclude(
        status__in=['completed', 'closed']
    )
    
    if existing_campaigns.exists():
        messages.warning(request, "Bạn đang có một chiến dịch đang chờ duyệt hoặc đang hoạt động. Bạn chỉ có thể tạo chiến dịch mới sau khi chiến dịch hiện tại kết thúc.")
        # Chuyển hướng người dùng về trang chi tiết hành trình của họ
        return redirect('journeys:journey_detail', pk=user.patient_profile.pk)

    # Nếu đủ điều kiện, xử lý form
    if request.method == 'POST':
        form = FundraisingCampaignForm(request.POST, request.FILES)
        if form.is_valid():
            campaign = form.save(commit=False)
            campaign.profile = user.patient_profile
            campaign.status = 'pending' # Mặc định là chờ duyệt
            campaign.save()
            messages.success(request, "Đã gửi yêu cầu tạo chiến dịch thành công! Vui lòng chờ quản trị viên phê duyệt.")
            return redirect('journeys:journey_detail', pk=user.patient_profile.pk)
    else:
        form = FundraisingCampaignForm()

    context = {'form': form}
    return render(request, 'fundraising/create_campaign_form.html', context)