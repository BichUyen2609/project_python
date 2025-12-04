# apps/fundraising/views.py
import json
import uuid
import logging
from decimal import Decimal 
from datetime import date
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.views.decorators.csrf import csrf_exempt
from django.contrib import messages
from django.db.models import Sum, F, Q
from django.db import transaction
from django.utils import timezone
from django.http import JsonResponse, HttpResponse
from django.conf import settings
from django.views.generic import ListView
from django.contrib.auth.mixins import LoginRequiredMixin

# Import Models & Forms
from .models import FundraisingCampaign, Donation, CampaignExpense, CampaignPostVerification
from apps.journeys.models import PatientProfile
from .forms import (
    CampaignStep1Form, CampaignStep2Form, CampaignStep3Form,
    CampaignUpdateForm, DonationForm, VerificationDocumentForm,
    ExpenseRequestForm
)
from apps.journeys.forms import JournalEntryForm
from apps.notifications.models import Notification # Giả sử bạn có app notification

# --- CẤU HÌNH TÀI KHOẢN TỔ CHỨC (NHẬN TIỀN) ---
ORG_BANK_ID = '970423'          # MBBank (Tra bảng mã VietQR)
ORG_ACCOUNT_NO = '00001008962'    # Số tài khoản của Quỹ
ORG_ACCOUNT_NAME = 'QUY TU THIEN TRAI TIM DUNG CAM'

logger = logging.getLogger(__name__)

# ==============================================================================
# 1. PUBLIC VIEWS (Xem Danh sách, Chi tiết & Sao kê)
# ==============================================================================

class CampaignListView(ListView):
    """
    Hiển thị danh sách chiến dịch gây quỹ với bộ lọc và thống kê.
    """
    model = FundraisingCampaign
    template_name = 'fundraising/campaign_list.html'
    context_object_name = 'campaigns'
    paginate_by = 9

    def get_queryset(self):
        # 1. Base Query: Chỉ lấy các chiến dịch đã công khai
        public_statuses = ['active', 'goal_reached', 'verifying', 'completed', 'closed']
        
        qs = FundraisingCampaign.objects.filter(
            status__in=public_statuses
        ).select_related('profile') 

        # 2. Xử lý Lọc (Filter) từ URL
        filter_type = self.request.GET.get('filter', 'active') 

        if filter_type == 'active':
            qs = qs.filter(status='active')
            
        elif filter_type == 'completed':
            qs = qs.filter(status__in=['goal_reached', 'verifying', 'completed', 'closed'])
            
        # 3. Sắp xếp: Ưu tiên 'active' lên đầu, sau đó đến ngày tạo mới nhất
        return qs.order_by('status', '-created_at')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # --- TÍNH TOÁN SỐ LIỆU THỐNG KÊ (STATS HEADER) ---
        total_raised_data = Donation.objects.filter(status='success').aggregate(total=Sum('amount'))
        context['total_raised'] = total_raised_data['total'] or 0

        context['total_donors'] = Donation.objects.filter(status='success').count()

        success_statuses = ['goal_reached', 'verifying', 'completed', 'closed']
        context['total_successful_campaigns'] = FundraisingCampaign.objects.filter(status__in=success_statuses).count()
        
        context['successful_campaigns'] = FundraisingCampaign.objects.filter(
            status__in=success_statuses
        ).select_related('profile').order_by('-updated_at')[:3]

        context['current_filter'] = self.request.GET.get('filter', 'active')

        return context


def campaign_detail_view(request, pk):
    """
    Trang chi tiết chiến dịch - XỬ LÝ LOGIC ĐA VAI TRÒ
    """
    campaign = get_object_or_404(FundraisingCampaign, pk=pk)
    
    # --- [SELF-HEALING] ---
    real_total = campaign.donations.filter(status='success').aggregate(Sum('amount'))['amount__sum'] or 0
    if campaign.current_amount != real_total:
        campaign.current_amount = real_total
        campaign.save(update_fields=['current_amount'])
    
    # --- PHÂN QUYỀN (ROLES) ---
    user = request.user
    is_owner = user.is_authenticated and user == campaign.profile.family_user
    
    # Kiểm tra vai trò đặc biệt (Volunteer/Expert) dựa trên Profile
    is_volunteer = user.is_authenticated and getattr(user.profile, 'user_type', '') == 'volunteer'
    is_expert = user.is_authenticated and getattr(user.profile, 'user_type', '') == 'medical_expert'
    is_staff = user.is_staff # Admin hệ thống

    # Logic hiển thị: Chỉ owner/staff/verifier mới thấy chiến dịch chưa public
    public_statuses = ['active', 'goal_reached', 'verifying', 'completed', 'closed']
    if campaign.status not in public_statuses and not (is_owner or is_staff or is_volunteer or is_expert):
        messages.warning(request, "Chiến dịch này đang chờ duyệt hoặc không tồn tại.")
        return redirect('fundraising:campaign_list')

    # Lấy dữ liệu hiển thị
    donations = campaign.donations.filter(status='success').order_by('-created_at')[:10]
    expenses = campaign.expenses.filter(status='approved').order_by('-date')
    expense_stats = campaign.expenses.filter(status='approved').values('category').annotate(total=Sum('amount'))
    
    # Kiểm tra user hiện tại đã donate bao nhiêu cho chiến dịch này
    user_donation_total = 0
    if user.is_authenticated:
        user_donation_total = campaign.donations.filter(donor=user, status='success').aggregate(Sum('amount'))['amount__sum'] or 0

    context = {
        'campaign': campaign,
        'donations': donations,
        'expenses': expenses,       
        'expense_stats': list(expense_stats), 
        
        # Flags cho Template
        'is_owner': is_owner,
        'is_volunteer': is_volunteer,
        'is_expert': is_expert,
        'user_donation_total': user_donation_total,
        
        'total_donors': campaign.donations.filter(status='success').count(),
    }
    return render(request, 'fundraising/campaign_detail.html', context)


def campaign_bank_statement_view(request, pk):
    """
    Trang Sao Kê Công Khai (Mô phỏng Open Banking).
    """
    campaign = get_object_or_404(FundraisingCampaign, pk=pk)
    
    # 1. Lấy dòng tiền vào
    donations = campaign.donations.filter(status='success').values(
        'created_at', 'donor_name', 'amount', 'message'
    ).annotate(type=F('payment_method'))

    # 2. Lấy dòng tiền ra
    expenses = campaign.expenses.filter(status='approved').values(
        'date', 'title', 'amount', 'category'
    )

    # 3. Gộp chung vào một list
    statement_list = []
    
    for d in donations:
        statement_list.append({
            'date': d['created_at'],
            'description': f"Ủng hộ từ {d['donor_name']}: {d['message']}",
            'amount': d['amount'],
            'is_income': True
        })
        
    for e in expenses:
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
# 2. CAMPAIGN CREATION WIZARD (Giữ nguyên)
# ==============================================================================

@login_required
def create_campaign_step1(request, journey_pk):
    profile = get_object_or_404(PatientProfile, pk=journey_pk)
    
    if request.user != profile.family_user:
        messages.error(request, "Bạn không có quyền thực hiện hành động này.")
        return redirect('journeys:journey_detail', pk=journey_pk)

    if request.method == 'POST':
        form = CampaignStep1Form(request.POST)
        if form.is_valid():
            data = form.cleaned_data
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
    profile = get_object_or_404(PatientProfile, pk=journey_pk)
    
    if request.user != profile.family_user:
        return redirect('journeys:journey_detail', pk=journey_pk)

    if 'campaign_step1' not in request.session:
        return redirect('fundraising:create_campaign_step1', journey_pk=journey_pk)

    if request.method == 'POST':
        form = CampaignStep2Form(request.POST)
        if form.is_valid():
            data = form.cleaned_data
            if data.get('treatment_date') and isinstance(data['treatment_date'], date):
                data['treatment_date'] = data['treatment_date'].isoformat()
            
            request.session['campaign_step2'] = data
            return redirect('fundraising:create_campaign_step3', journey_pk=journey_pk)
    else:
        initial_data = request.session.get('campaign_step2', {})
        form = CampaignStep2Form(initial=initial_data)
        
    return render(request, 'fundraising/create_campaign_step2.html', {'form': form, 'profile': profile})


@login_required
def create_campaign_step3(request, journey_pk):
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
            
            campaign.title = step1.get('title')
            campaign.goal_amount = step1.get('goal_amount')
            campaign.description = step1.get('description')
            
            campaign.hospital_name = step2.get('hospital_name')
            campaign.doctor_name = step2.get('doctor_name')
            campaign.treatment_date = step2.get('treatment_date') or None
            campaign.contact_phone = step2.get('contact_phone')
            campaign.contact_email = step2.get('contact_email')
            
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
    profile = get_object_or_404(PatientProfile, pk=journey_pk)
    draft_id = request.session.get('draft_campaign_id')
    
    if not draft_id:
        messages.error(request, "Không tìm thấy bản nháp. Vui lòng thử lại.")
        return redirect('fundraising:create_campaign_step1', journey_pk=journey_pk)
        
    campaign = get_object_or_404(FundraisingCampaign, id=draft_id, status='draft')
    
    context = {
        'campaign': campaign,
        'profile': profile,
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
# 4. EXPENSE REQUEST (GIA ĐÌNH YÊU CẦU GIẢI NGÂN)
# ==============================================================================

@login_required
def create_expense_request(request, pk):
    """
    Cho phép Gia đình tạo yêu cầu giải ngân.
    LOGIC MỚI: Kiểm tra kỹ số dư khả dụng (Remaining Balance).
    """
    campaign = get_object_or_404(FundraisingCampaign, pk=pk)

    # Check quyền Owner
    if request.user != campaign.profile.family_user:
        messages.error(request, "Bạn không có quyền thực hiện hành động này.")
        return redirect('fundraising:campaign_detail', pk=pk)

    # [LOGIC] Chỉ cho phép giải ngân khi có tiền
    if campaign.current_amount <= 0:
        messages.error(request, "Chiến dịch chưa có kinh phí để giải ngân.")
        return redirect('fundraising:campaign_detail', pk=pk)

    if request.method == 'POST':
        form = ExpenseRequestForm(request.POST, campaign=campaign)
        if form.is_valid():
            expense = form.save(commit=False)
            
            # [LOGIC] Kiểm tra số dư khả dụng
            # remaining = current - total_spent (đã approved) - total_pending (đang chờ duyệt)
            # Cần tính cả các khoản đang chờ duyệt để tránh gửi nhiều đơn vượt quá tiền
            pending_amount = campaign.expenses.filter(status__in=['pending', 'verified']).aggregate(Sum('amount'))['amount__sum'] or 0
            spent_amount = campaign.total_spent # property từ model
            available_balance = campaign.current_amount - spent_amount - pending_amount
            
            if expense.amount > available_balance:
                messages.error(request, f"Số dư khả dụng không đủ! Hiện tại còn: {available_balance:,.0f}đ (Đã trừ các khoản đang chờ duyệt).")
                return render(request, 'fundraising/create_expense_request.html', {'form': form, 'campaign': campaign})

            expense.campaign = campaign
            expense.status = 'pending'
            expense.save()
            form.save_m2m()
            
            # [NOTIFICATION] Báo cho Admin/Volunteer biết có yêu cầu mới
            # (Phần này thường dùng Group permission hoặc gửi mail)
            
            messages.success(request, "Đã gửi yêu cầu giải ngân thành công! Vui lòng chờ BQT phê duyệt.")
            return redirect('fundraising:campaign_detail', pk=pk)
    else:
        form = ExpenseRequestForm(campaign=campaign)

    return render(request, 'fundraising/create_expense_request.html', {
        'form': form, 
        'campaign': campaign
    })


# ==============================================================================
# 5. DONATION PROCESS (QUYÊN GÓP)
# ==============================================================================

def donate_view(request, pk):
    """
    Bước 1: Nhập số tiền.
    LOGIC MỚI: Chặn tạo đơn mới nếu đã đạt mục tiêu hoặc đóng.
    """
    campaign = get_object_or_404(FundraisingCampaign, pk=pk)
    
    # [LOGIC] Chặn quyên góp nếu chiến dịch đã đóng hoặc bị từ chối
    if campaign.status in ['closed', 'rejected', 'pending', 'draft']:
        messages.warning(request, "Chiến dịch này hiện không tiếp nhận quyên góp.")
        return redirect('fundraising:campaign_detail', pk=pk)
    
    # [LOGIC] Nếu đã đạt mục tiêu (goal_reached), cảnh báo nhưng vẫn cho phép
    if campaign.status == 'goal_reached':
        messages.info(request, "Chiến dịch đã đạt mục tiêu! Bạn có thể cân nhắc ủng hộ các hoàn cảnh khác khó khăn hơn.")

    if request.method == 'POST':
        form = DonationForm(request.POST)
        if form.is_valid():
            donation = form.save(commit=False)
            donation.campaign = campaign
            
            if request.user.is_authenticated:
                donation.donor = request.user
                if not donation.donor_email:
                    donation.donor_email = request.user.email
            
            random_str = uuid.uuid4().hex[:8].upper()
            order_id = f"DN{campaign.id}X{random_str}" 
            
            donation.order_id = order_id
            donation.status = 'pending'
            donation.payment_method = 'vietqr'
            donation.save()
            
            return redirect('fundraising:payment_gateway', order_id=order_id)
    else:
        initial = {}
        if request.user.is_authenticated:
            initial['donor_name'] = request.user.first_name or request.user.username
            initial['donor_email'] = request.user.email
        form = DonationForm(initial=initial)

    return render(request, 'fundraising/donate_form.html', {'form': form, 'campaign': campaign})


def payment_gateway_view(request, order_id):
    donation = get_object_or_404(Donation, order_id=order_id)
    
    if donation.status == 'success':
        return redirect('fundraising:donation_success', order_id=order_id)

    vietqr_url = (
        f"https://img.vietqr.io/image/{ORG_BANK_ID}-{ORG_ACCOUNT_NO}-compact2.png"
        f"?amount={int(donation.amount)}"
        f"&addInfo={donation.order_id}"
        f"&accountName={ORG_ACCOUNT_NAME}"
    )

    context = {
        'donation': donation,
        'vietqr_url': vietqr_url,
        'org_account_no': ORG_ACCOUNT_NO,
        'org_bank_name': "MBBank", 
        'org_account_name': ORG_ACCOUNT_NAME,
        'is_debug': settings.DEBUG 
    }
    return render(request, 'fundraising/payment_gateway.html', context)


def check_order_status_api(request, order_id):
    try:
        donation = Donation.objects.get(order_id=order_id)
        return JsonResponse({'status': donation.status})
    except Donation.DoesNotExist:
        return JsonResponse({'status': 'not_found'}, status=404)


# ==============================================================================
# 6. WEBHOOK & CONFIRMATION (TRÁI TIM XỬ LÝ TIỀN)
# ==============================================================================

@csrf_exempt
def casso_webhook_view(request):
    """
    Webhook nhận tiền từ ngân hàng.
    LOGIC: Phải xử lý tiền kể cả khi chiến dịch đã đóng (Late money).
    """
    if request.method != 'POST':
        return HttpResponse("Method not allowed", status=405)

    try:
        json_data = json.loads(request.body)
        transactions = json_data.get('data', [])
        count_success = 0

        for trans in transactions:
            description = trans.get('description', '').upper()
            amount = float(trans.get('amount', 0))
            tid = trans.get('tid') or trans.get('id')

            pending_donations = Donation.objects.filter(status='pending')
            target_donation = None
            
            for donation in pending_donations:
                if donation.order_id.upper() in description:
                    target_donation = donation
                    break
            
            if target_donation:
                required_amount = float(target_donation.amount)
                # Cho phép sai số nhỏ (phòng trường hợp làm tròn)
                if amount >= required_amount - 1000: 
                    confirm_donation(target_donation, tid)
                    count_success += 1
            else:
                logger.warning(f"Unmatched Transaction: {description} - {amount}")

        return JsonResponse({'error': 0, 'message': f'Updated {count_success} transactions'})

    except Exception as e:
        logger.error(f"Webhook Error: {str(e)}")
        return JsonResponse({'error': 1, 'message': str(e)}, status=500)


def confirm_donation(donation, bank_tid):
    """
    Xác nhận tiền vào & Cập nhật trạng thái chiến dịch.
    Xử lý logic VƯỢT NGƯỠNG (401tr/400tr).
    """
    if donation.status == 'success':
        return

    try:
        with transaction.atomic():
            # 1. Update Donation
            donation.status = 'success'
            donation.transaction_id = bank_tid
            donation.is_paid = True
            donation.save()
            
            # 2. Update Campaign Balance (Lock row để tránh race condition)
            campaign = FundraisingCampaign.objects.select_for_update().get(pk=donation.campaign.pk)
            
            old_amount = campaign.current_amount
            new_amount = old_amount + donation.amount
            campaign.current_amount = new_amount
            
            # 3. LOGIC TRẠNG THÁI & VƯỢT NGƯỠNG
            if campaign.status == 'active':
                if new_amount >= campaign.goal_amount:
                    campaign.status = 'goal_reached'
                    
                    # [NOTIFICATION] Báo cho chủ chiến dịch
                    Notification.objects.create(
                        sender=None, # System
                        recipient=campaign.profile.family_user,
                        title="Chúc mừng! Chiến dịch đạt mục tiêu",
                        message=f"Chiến dịch '{campaign.title}' đã quyên góp đủ {new_amount:,.0f}đ. Bạn có thể bắt đầu yêu cầu giải ngân.",
                        notification_type='system',
                        link=f"/fundraising/campaign/{campaign.id}/"
                    )
            
            campaign.save()
            
            # [NOTIFICATION] Cảm ơn người ủng hộ (Nếu là user)
            if donation.donor:
                Notification.objects.create(
                    sender=None,
                    recipient=donation.donor,
                    title="Cảm ơn tấm lòng của bạn",
                    message=f"Khoản ủng hộ {donation.amount:,.0f}đ cho bé {campaign.profile.nickname} đã được ghi nhận.",
                    notification_type='system',
                    link=f"/fundraising/campaign/{campaign.id}/"
                )

    except Exception as e:
        logger.error(f"Error confirming donation {donation.order_id}: {e}")


def donation_success_view(request, order_id):
    """Trang cảm ơn sau khi thanh toán thành công."""
    donation = get_object_or_404(Donation, order_id=order_id)
    return render(request, 'fundraising/donate_success.html', {'donation': donation})

class DonorHistoryView(LoginRequiredMixin, ListView):
    """
    Hiển thị lịch sử quyên góp của nhà hảo tâm đang đăng nhập.
    """
    model = Donation
    template_name = 'fundraising/donor_history.html'
    context_object_name = 'donations'
    paginate_by = 10

    def get_queryset(self):
        # Lấy tất cả donation của user hiện tại, sắp xếp mới nhất
        return Donation.objects.filter(
            donor=self.request.user,
            status='success'  # Chỉ hiện đơn thành công
        ).select_related('campaign', 'campaign__profile').order_by('-created_at')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Tính tổng số tiền user đã quyên góp
        total_donated = self.get_queryset().aggregate(total=Sum('amount'))['total'] or 0
        context['total_donated'] = total_donated
        return context