from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Sum, Count
from datetime import date

from .models import FundraisingCampaign, Donation
from .forms import CampaignStep1Form, CampaignStep2Form, CampaignStep3Form
from apps.journeys.models import PatientProfile

def campaign_list_view(request):
    """Hiển thị danh sách các chiến dịch gây quỹ."""
    active_campaigns = FundraisingCampaign.objects.filter(status='active').order_by('-created_at')[:3]
    successful_campaigns = FundraisingCampaign.objects.filter(status='completed').order_by('-created_at')[:3]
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
def create_campaign_step1(request, journey_pk):
    """Bước 1: Thông tin cơ bản của chiến dịch."""
    profile = get_object_or_404(PatientProfile, pk=journey_pk)
    
    if request.user != profile.family_user:
        messages.error(request, "Bạn không có quyền thực hiện hành động này.")
        return redirect('journeys:journey_detail', pk=journey_pk)

    if request.method == 'POST':
        form = CampaignStep1Form(request.POST)
        if form.is_valid():
            step1_data = form.cleaned_data
            # Chuyển Decimal sang string để lưu session
            if 'goal_amount' in step1_data:
                step1_data['goal_amount'] = str(step1_data['goal_amount'])

            request.session['step1_data'] = step1_data
            return redirect('fundraising:create_campaign_step2', journey_pk=journey_pk)
    else:
        form = CampaignStep1Form(initial=request.session.get('step1_data', {}))
        
    return render(request, 'fundraising/create_campaign_step1.html', {'form': form, 'profile': profile})

@login_required
def create_campaign_step2(request, journey_pk):
    """Bước 2: Chi tiết y tế & Liên hệ (ĐÃ SỬA LỖI UNBOUND LOCAL ERROR)."""
    profile = get_object_or_404(PatientProfile, pk=journey_pk)
    
    if request.user != profile.family_user:
        messages.error(request, "Bạn không có quyền thực hiện hành động này.")
        return redirect('journeys:journey_detail', pk=journey_pk)

    if request.method == 'POST':
        form = CampaignStep2Form(request.POST)
        # [FIX]: Đưa if form.is_valid() vào bên trong khối if POST
        if form.is_valid():
            step2_data = form.cleaned_data
            
            # Xử lý ngày tháng (Date Object -> String ISO)
            treatment_date = step2_data.get('treatment_date')
            if treatment_date and isinstance(treatment_date, date):
                step2_data['treatment_date'] = treatment_date.isoformat()
            
            request.session['step2_data'] = step2_data
            return redirect('fundraising:create_campaign_step3', journey_pk=journey_pk)
    else:
        # [FIX]: Xử lý trường hợp GET request
        form = CampaignStep2Form(initial=request.session.get('step2_data', {}))
        
    return render(request, 'fundraising/create_campaign_step2.html', {'form': form, 'profile': profile})

@login_required
def create_campaign_step3(request, journey_pk):
    """Bước 3: Tải lên tài liệu xác thực."""
    profile = get_object_or_404(PatientProfile, pk=journey_pk)
    
    if request.user != profile.family_user:
        messages.error(request, "Bạn không có quyền thực hiện hành động này.")
        return redirect('journeys:journey_detail', pk=journey_pk)

    if request.method == 'POST':
        # Ở bước này chỉ chuyển hướng, file sẽ được upload thực sự ở bước xác nhận (Confirmation)
        # để tránh phức tạp hóa việc lưu file tạm vào session.
        return redirect('fundraising:create_campaign_confirmation', journey_pk=journey_pk)

    form = CampaignStep3Form()
    return render(request, 'fundraising/create_campaign_step3.html', {'form': form, 'profile': profile})

@login_required
def create_campaign_confirmation(request, journey_pk):
    """Bước 4: Xác nhận và Gửi duyệt."""
    profile = get_object_or_404(PatientProfile, pk=journey_pk)
    
    if request.user != profile.family_user:
        messages.error(request, "Bạn không có quyền thực hiện hành động này.")
        return redirect('journeys:journey_detail', pk=journey_pk)
        
    step1_data = request.session.get('step1_data', {})
    step2_data = request.session.get('step2_data', {})
    
    if not all([step1_data, step2_data]):
        messages.error(request, "Thông tin chưa đầy đủ, vui lòng bắt đầu lại.")
        return redirect('fundraising:create_campaign_step1', journey_pk=journey_pk)
    if request.method == 'POST':
        form1 = CampaignStep1Form(step1_data)
        form2 = CampaignStep2Form(step2_data) # Dữ liệu này chứa hospital_name, doctor_name...
        form3 = CampaignStep3Form(request.POST, request.FILES)

        if form1.is_valid() and form2.is_valid() and form3.is_valid():
            
            # --- [FIX LỖI TẠI ĐÂY] ---
            # 1. Lấy dữ liệu Bước 1 (Thông tin chiến dịch)
            campaign_data = form1.cleaned_data
            
            # 2. Lấy dữ liệu Bước 2 (Thông tin liên hệ) - Chỉ lấy những trường CÓ trong FundraisingCampaign Model
            contact_data = {
                'contact_phone': form2.cleaned_data['contact_phone'],
                'contact_email': form2.cleaned_data['contact_email'],
            }
            
            # 3. Gộp toàn bộ dữ liệu an toàn (Chỉ bao gồm các trường của FundraisingCampaign)
            final_data = {**campaign_data, **contact_data}
            # --- END FIX ---
            
            # Tạo đối tượng campaign
            campaign = FundraisingCampaign(**final_data)
            campaign.profile = profile
            campaign.status = 'pending'

            # Gán file từ form3
            campaign.diagnosis_document = form3.cleaned_data['diagnosis_document']
            campaign.cost_estimate_document = form3.cleaned_data['cost_estimate_document']
            campaign.personal_id_document = form3.cleaned_data['personal_id_document']
            campaign.child_photo = form3.cleaned_data.get('child_photo')
            
            campaign.save()

            # Xóa dữ liệu khỏi session sau khi thành công
            if 'step1_data' in request.session: del request.session['step1_data']
            if 'step2_data' in request.session: del request.session['step2_data']

            messages.success(request, "Đã gửi yêu cầu tạo chiến dịch thành công! Vui lòng chờ phê duyệt.")
            return redirect('journeys:journey_detail', pk=journey_pk)
        else:
            messages.error(request, "Có lỗi xảy ra, vui lòng kiểm tra lại các tệp đã tải lên.")
            # Nếu lỗi, hiển thị lại trang xác nhận kèm form lỗi
            context = {
                'step1_data': step1_data, 
                'step2_data': step2_data, 
                'form3': form3, 
                'profile': profile
            }
            return render(request, 'fundraising/create_confirmation.html', context)

    # GET request: Hiển thị trang xác nhận
    context = {
        'step1_data': step1_data,
        'step2_data': step2_data,
        'form3': CampaignStep3Form(), # Form trống để user upload file
        'profile': profile
    }
    return render(request, 'fundraising/create_confirmation.html', context)