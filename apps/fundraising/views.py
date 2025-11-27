# apps/fundraising/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Sum, F, Q
from django.db import transaction
from django.utils import timezone
from datetime import date
import uuid 

# Import Models
from .models import FundraisingCampaign, Donation, CampaignExpense, CampaignPostVerification
from apps.journeys.models import PatientProfile

# Import Forms
from .forms import (
    CampaignStep1Form, CampaignStep2Form, CampaignStep3Form,
    CampaignUpdateForm, DonationForm, VerificationDocumentForm
)
from apps.journeys.forms import JournalEntryForm

# ==============================================================================
# 1. PUBLIC VIEWS (Xem Danh sách, Chi tiết & Sao kê)
# ==============================================================================

def campaign_list_view(request):
    """Hiển thị danh sách các chiến dịch gây quỹ."""
    active_campaigns = FundraisingCampaign.objects.filter(status='active').order_by('-created_at')[:6]
    successful_campaigns = FundraisingCampaign.objects.filter(status='completed').order_by('-created_at')[:3]
    
    total_stats = FundraisingCampaign.objects.filter(status__in=['completed', 'goal_reached']).aggregate(
        total_raised=Sum('current_amount')
    )
    total_donors = Donation.objects.filter(status='success').values('donor').distinct().count() 
    total_successful = FundraisingCampaign.objects.filter(status='completed').count()
    
    context = {
        'active_campaigns': active_campaigns,
        'successful_campaigns': successful_campaigns,
        'total_raised': total_stats['total_raised'] or 0,
        'total_donors': total_donors,
        'total_successful_campaigns': total_successful,
    }
    return render(request, 'fundraising/campaign_list.html', context)


def campaign_detail_view(request, pk):
    """Trang chi tiết chiến dịch."""
    campaign = get_object_or_404(FundraisingCampaign, pk=pk)
    
    is_owner = request.user.is_authenticated and request.user == campaign.profile.family_user
    is_visible_public = campaign.status in ['active', 'goal_reached', 'verifying', 'completed', 'closed']
    
    if not is_visible_public and not is_owner and not request.user.is_staff:
        messages.warning(request, "Chiến dịch này đang chờ duyệt hoặc không tồn tại.")
        return redirect('fundraising:campaign_list')

    # 1. Lấy danh sách ủng hộ (Chỉ lấy đơn thành công)
    donations = campaign.donations.filter(status='success').order_by('-created_at')[:10]
    
    # 2. Lấy danh sách chi tiêu đã được duyệt (status='approved')
    expenses = campaign.expenses.filter(status='approved').order_by('-date')
    
    # 3. Dữ liệu biểu đồ
    expense_stats = campaign.expenses.filter(status='approved').values('category').annotate(total=Sum('amount'))
    
    context = {
        'campaign': campaign,
        'donations': donations,
        'expenses': expenses,       
        'expense_stats': list(expense_stats), 
        'is_owner': is_owner,
        'total_donors': campaign.donations.filter(status='success').count(),
    }
    return render(request, 'fundraising/campaign_detail.html', context)


def campaign_bank_statement_view(request, pk):
    """
    [NEW] Trang Sao Kê Công Khai (Mô phỏng Open Banking).
    Hiển thị toàn bộ dòng tiền VÀO (Donate) và dòng tiền RA (Expense) theo thời gian thực.
    """
    campaign = get_object_or_404(FundraisingCampaign, pk=pk)
    
    # 1. Lấy dòng tiền vào
    donations = campaign.donations.filter(status='success').values(
        'created_at', 'donor_name', 'amount', 'message'
    ).annotate(type=F('payment_method')) # Dùng tạm field payment_method để đánh dấu loại

    # 2. Lấy dòng tiền ra
    expenses = campaign.expenses.filter(status='approved').values(
        'date', 'title', 'amount', 'category'
    )

    # 3. Gộp chung vào một list để hiển thị (Giả lập API ngân hàng trả về)
    statement_list = []
    
    for d in donations:
        statement_list.append({
            'date': d['created_at'],
            'description': f"Ủng hộ từ {d['donor_name']}: {d['message']}",
            'amount': d['amount'],
            'is_income': True
        })
        
    for e in expenses:
        # Convert date sang datetime để sort được
        dt = timezone.datetime(e['date'].year, e['date'].month, e['date'].day)
        dt = timezone.make_aware(dt)
        statement_list.append({
            'date': dt,
            'description': f"CHI TIÊU: {e['title']} ({e['category']})",
            'amount': e['amount'],
            'is_income': False
        })

    # Sắp xếp theo thời gian mới nhất
    statement_list.sort(key=lambda x: x['date'], reverse=True)

    context = {
        'campaign': campaign,
        'transactions': statement_list
    }
    return render(request, 'fundraising/public_statement.html', context)


# ==============================================================================
# 2. CAMPAIGN CREATION WIZARD (Cập nhật để lưu Tài khoản Ngân hàng)
# ==============================================================================

@login_required
def create_campaign_step1(request, journey_pk):
    """Bước 1: Thông tin cơ bản."""
    profile = get_object_or_404(PatientProfile, pk=journey_pk)
    
    if request.user != profile.family_user:
        messages.error(request, "Bạn không có quyền thực hiện hành động này.")
        return redirect('journeys:journey_detail', pk=journey_pk)

    if request.method == 'POST':
        form = CampaignStep1Form(request.POST)
        if form.is_valid():
            data = form.cleaned_data
            # Chuyển Decimal sang str để lưu session
            if 'goal_amount' in data:
                data['goal_amount'] = str(data['goal_amount'])
            
            request.session['campaign_step1'] = data
            return redirect('fundraising:create_campaign_step2', journey_pk=journey_pk)
    else:
        initial_data = request.session.get('campaign_step1', {})
        form = CampaignStep1Form(initial=initial_data)
        
    return render(request, 'fundraising/create_campaign_step1.html', {'form': form, 'profile': profile})


@login_required
def create_campaign_step2(request, journey_pk):
    """Bước 2: Thông tin Y tế & TÀI KHOẢN NHẬN TIỀN."""
    profile = get_object_or_404(PatientProfile, pk=journey_pk)
    
    if request.user != profile.family_user:
        return redirect('journeys:journey_detail', pk=journey_pk)

    if 'campaign_step1' not in request.session:
        return redirect('fundraising:create_campaign_step1', journey_pk=journey_pk)

    if request.method == 'POST':
        form = CampaignStep2Form(request.POST)
        if form.is_valid():
            data = form.cleaned_data
            # Xử lý ngày tháng
            if data.get('treatment_date') and isinstance(data['treatment_date'], date):
                data['treatment_date'] = data['treatment_date'].isoformat()
            
            # Lưu toàn bộ data (bao gồm cả beneficiary_bank...) vào session
            request.session['campaign_step2'] = data
            return redirect('fundraising:create_campaign_step3', journey_pk=journey_pk)
    else:
        initial_data = request.session.get('campaign_step2', {})
        form = CampaignStep2Form(initial=initial_data)
        
    return render(request, 'fundraising/create_campaign_step2.html', {'form': form, 'profile': profile})


@login_required
def create_campaign_step3(request, journey_pk):
    """Bước 3: Tải tài liệu minh chứng & Lưu DB."""
    profile = get_object_or_404(PatientProfile, pk=journey_pk)
    
    step1 = request.session.get('campaign_step1')
    step2 = request.session.get('campaign_step2')
    
    if not step1 or not step2:
        messages.warning(request, "Vui lòng hoàn thành các bước trước.")
        return redirect('fundraising:create_campaign_step1', journey_pk=journey_pk)

    if request.method == 'POST':
        form = CampaignStep3Form(request.POST, request.FILES)
        
        if form.is_valid():
            campaign = form.save(commit=False)
            campaign.profile = profile
            campaign.status = 'draft'
            
            # --- Map dữ liệu Bước 1 ---
            campaign.title = step1.get('title')
            campaign.goal_amount = step1.get('goal_amount')
            campaign.description = step1.get('description')
            
            # --- Map dữ liệu Bước 2 (Bao gồm Y tế & Ngân hàng) ---
            campaign.hospital_name = step2.get('hospital_name')
            campaign.doctor_name = step2.get('doctor_name')
            campaign.treatment_date = step2.get('treatment_date') or None
            campaign.contact_phone = step2.get('contact_phone')
            campaign.contact_email = step2.get('contact_email')
            
            # [NEW] Map thông tin tài khoản thụ hưởng
            campaign.beneficiary_bank = step2.get('beneficiary_bank')
            campaign.beneficiary_number = step2.get('beneficiary_number')
            campaign.beneficiary_name = step2.get('beneficiary_name')
            
            campaign.save()
            request.session['draft_campaign_id'] = campaign.id
            
            return redirect('fundraising:create_campaign_confirmation', journey_pk=journey_pk)
    else:
        form = CampaignStep3Form()

    return render(request, 'fundraising/create_campaign_step3.html', {'form': form, 'profile': profile})


@login_required
def create_campaign_confirmation(request, journey_pk):
    """Bước 4: Xem lại và Gửi duyệt."""
    profile = get_object_or_404(PatientProfile, pk=journey_pk)
    draft_id = request.session.get('draft_campaign_id')
    
    if not draft_id:
        messages.error(request, "Không tìm thấy bản nháp. Vui lòng thử lại.")
        return redirect('fundraising:create_campaign_step1', journey_pk=journey_pk)
        
    campaign = get_object_or_404(FundraisingCampaign, id=draft_id, status='draft')
    
    context = {
        'campaign': campaign,
        'profile': profile,
        # Truyền object campaign để hiển thị lại thông tin
        'step1_data': {
            'title': campaign.title,
            'patient_name': profile.nickname,
            'goal_amount': campaign.goal_amount,
            'description': campaign.description
        },
        'step2_data': {
            'hospital_name': campaign.hospital_name,
            'doctor_name': campaign.doctor_name,
            'beneficiary_info': f"{campaign.beneficiary_number} - {campaign.beneficiary_bank}"
        },
        'doc_data': {'name': campaign.diagnosis_document.name if campaign.diagnosis_document else "Đã tải lên"},
        'image_data': {'content': None},
        'step3_data': {'allow_donations': True, 'allow_community_support': True},
        'privacy_display': 'Công khai'
    }
    
    if request.method == 'POST':
        campaign.status = 'pending'
        campaign.created_at = timezone.now()
        campaign.save()
        
        # Dọn dẹp session
        keys = ['campaign_step1', 'campaign_step2', 'draft_campaign_id']
        for key in keys:
            if key in request.session:
                del request.session[key]
                
        messages.success(request, "Chiến dịch đã được gửi thành công! Vui lòng chờ Ban quản trị phê duyệt.")
        return redirect('fundraising:campaign_detail', pk=campaign.pk)

    return render(request, 'fundraising/create_confirmation.html', context)


# ==============================================================================
# 3. MANAGEMENT VIEWS
# ==============================================================================

@login_required
def campaign_update_view(request, pk):
    """Chủ sở hữu cập nhật thông tin chiến dịch."""
    campaign = get_object_or_404(FundraisingCampaign, pk=pk)
    
    if request.user != campaign.profile.family_user:
        messages.error(request, "Bạn không có quyền sửa chiến dịch này.")
        return redirect('fundraising:campaign_detail', pk=pk)

    if request.method == 'POST':
        form = CampaignUpdateForm(request.POST, instance=campaign)
        if form.is_valid():
            form.save()
            messages.success(request, "Đã cập nhật thông tin chiến dịch thành công!")
            return redirect('fundraising:campaign_detail', pk=pk)
    else:
        form = CampaignUpdateForm(instance=campaign)
    
    return render(request, 'fundraising/campaign_update.html', {'form': form, 'campaign': campaign})


@login_required
def post_campaign_news(request, pk):
    """Đăng tin cập nhật (Update News)."""
    campaign = get_object_or_404(FundraisingCampaign, pk=pk)
    
    if request.user != campaign.profile.family_user:
        messages.error(request, "Bạn không có quyền đăng tin.")
        return redirect('fundraising:campaign_detail', pk=pk)
        
    if request.method == 'POST':
        form = JournalEntryForm(request.POST, request.FILES)
        if form.is_valid():
            entry = form.save(commit=False)
            entry.profile = campaign.profile
            entry.title = f"[Cập nhật gây quỹ] {entry.title}" 
            entry.save()
            
            messages.success(request, "Đã đăng tin cập nhật thành công!")
            return redirect('fundraising:campaign_detail', pk=pk)
    else:
        form = JournalEntryForm()
        
    return render(request, 'fundraising/campaign_post_news.html', {'form': form, 'campaign': campaign})


@login_required
def upload_verification_document(request, pk):
    """Chức năng upload hóa đơn/chứng từ."""
    campaign = get_object_or_404(FundraisingCampaign, pk=pk)
    
    if request.user != campaign.profile.family_user:
        messages.error(request, "Bạn không có quyền thực hiện hành động này.")
        return redirect('fundraising:campaign_detail', pk=pk)
        
    if request.method == 'POST':
        form = VerificationDocumentForm(request.POST, request.FILES)
        if form.is_valid():
            doc = form.save(commit=False)
            doc.campaign = campaign
            doc.is_verified_by_admin = False 
            doc.save()
            messages.success(request, "Đã tải lên chứng từ thành công! Vui lòng chờ BQT xác thực.")
            return redirect('fundraising:campaign_detail', pk=pk)
    else:
        form = VerificationDocumentForm()
        
    return render(request, 'fundraising/upload_verification.html', {'form': form, 'campaign': campaign})


# ==============================================================================
# 4. DONATION & PAYMENT VIEWS
# ==============================================================================

@login_required(login_url='users:login')
def donate_view(request, pk):
    """
    Trang nhập thông tin ủng hộ và điều hướng thanh toán.
    Bắt buộc đăng nhập để quản lý user và tránh spam.
    """
    campaign = get_object_or_404(FundraisingCampaign, pk=pk)
    
    if campaign.status in ['closed', 'rejected']:
        messages.warning(request, "Chiến dịch này đã kết thúc.")
        return redirect('fundraising:campaign_detail', pk=pk)

    if request.method == 'POST':
        form = DonationForm(request.POST)
        if form.is_valid():
            # 1. Tạo bản ghi Donation (Status = Pending)
            donation = form.save(commit=False)
            donation.campaign = campaign
            donation.donor = request.user # Đã có login_required nên user luôn tồn tại
            
            # Tạo mã đơn hàng duy nhất
            order_id = f"DONATE_{campaign.id}_{uuid.uuid4().hex[:8].upper()}"
            donation.order_id = order_id
            donation.status = 'pending' 
            donation.save()
            
            payment_method = form.cleaned_data.get('payment_method')

            # 2. Điều hướng
            if payment_method in ['momo', 'zalopay', 'bank_transfer']:
                return redirect('fundraising:payment_simulation', order_id=donation.order_id)
            else:
                messages.info(request, "Vui lòng liên hệ trực tiếp để ủng hộ tiền mặt.")
                return redirect('fundraising:campaign_detail', pk=pk)
    else:
        initial = {
            'donor_name': request.user.first_name or request.user.username
        }
        form = DonationForm(initial=initial)

    return render(request, 'fundraising/donate_form.html', {'form': form, 'campaign': campaign})


def payment_simulation_view(request, order_id):
    """View giả lập cổng thanh toán."""
    donation = get_object_or_404(Donation, order_id=order_id)
    
    if request.method == "POST":
        action = request.POST.get('action')
        if action == 'success':
            return handle_payment_success(request, donation)
        else:
            donation.status = 'failed'
            donation.save()
            messages.error(request, "Giao dịch thất bại hoặc bị hủy.")
            return redirect('fundraising:campaign_detail', pk=donation.campaign.id)
            
    return render(request, 'fundraising/payment_simulation.html', {'donation': donation})


def handle_payment_success(request, donation):
    """Hàm xử lý logic khi thanh toán thành công."""
    if donation.status == 'success':
        return redirect('fundraising:donation_success', pk=donation.campaign.id)

    try:
        with transaction.atomic():
            donation.status = 'success'
            donation.is_paid = True 
            donation.save()
            
            campaign = donation.campaign
            campaign.current_amount = F('current_amount') + donation.amount
            campaign.save()
            
            campaign.refresh_from_db()
            if campaign.current_amount >= campaign.goal_amount and campaign.status == 'active':
                campaign.status = 'goal_reached'
                campaign.save()
                
        messages.success(request, f"Cảm ơn! Đã nhận được {donation.amount:,.0f} đ.")
        return redirect('fundraising:donation_success', pk=campaign.id)
        
    except Exception as e:
        print(e)
        messages.error(request, "Lỗi hệ thống khi cập nhật số dư.")
        return redirect('fundraising:campaign_detail', pk=donation.campaign.id)


def donation_success_view(request, pk):
    """Trang cảm ơn."""
    campaign = get_object_or_404(FundraisingCampaign, pk=pk)
    return render(request, 'fundraising/donate_success.html', {'campaign': campaign})