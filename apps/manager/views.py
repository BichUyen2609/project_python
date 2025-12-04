# --- 1. CÁC IMPORT CẦN THIẾT ---
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.urls import reverse_lazy, reverse
from django.views.generic import ListView, CreateView, UpdateView, DeleteView, View, TemplateView
from django.db.models import Q, Count, Sum, F
from django.db import transaction
from django.contrib.auth.decorators import login_required, user_passes_test
from django.utils.decorators import method_decorator
from django.views.decorators.http import require_POST
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.messages.views import SuccessMessageMixin as DjangoSuccessMessageMixin
from django.http import HttpResponseRedirect, StreamingHttpResponse
from django.utils.timezone import localtime
import csv
import json
from datetime import timedelta
from django.db.models.functions import TruncDay, TruncMonth
from django.utils import timezone
from django.db.models import F, ExpressionWrapper, IntegerField
import datetime



# Import Models & Forms
from apps.community.models import (
    ForumTopic, 
    CommunityEvent, 
    CommunityGroup, 
    GroupMember, 
    UserFollow,
    ForumPost,
    PostComment,
    AUDIENCE_CHOICES
)
from apps.knowledge.models import KnowledgeArticle, KnowledgeCategory, KnowledgeVideo
from apps.fundraising.models import FundraisingCampaign, CampaignExpense, Donation
from apps.users.models import UserProfile, User
from apps.journeys.models import PatientProfile, JournalEntry
from apps.notifications.models import Notification



from .forms import (
    TopicForm, EventForm, GroupForm, 
    ArticleForm, CategoryForm, VideoForm,
    CampaignSettingsForm, ExpenseForm,
    UserRoleForm
)
from apps.fundraising.services import execute_payout_transaction

# --- 2. MIXINS & HELPER FUNCTIONS (ĐỂ Ở ĐẦU FILE) ---

def is_staff_check(user):
    """Hàm kiểm tra quyền Admin/Staff dùng cho @user_passes_test"""
    return user.is_authenticated and user.is_staff

class AdminRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Mixin bắt buộc User phải là Staff mới được truy cập Class View"""
    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.is_staff

class SuccessMessageMixin(DjangoSuccessMessageMixin):
    """Mixin hiển thị thông báo thành công (Wrapper)"""
    pass

class BaseDeleteView(AdminRequiredMixin, DeleteView):
    """Base View cho chức năng xóa, tích hợp sẵn check quyền và template xóa"""
    template_name = 'manager/confirm_delete.html'
    
    def delete(self, request, *args, **kwargs):
        messages.success(self.request, "Đã xóa dữ liệu thành công.")
        return super().delete(request, *args, **kwargs)

# ==============================================================================
# 1. DASHBOARD TỔNG QUAN
# ==============================================================================

class AdminDashboardView(AdminRequiredMixin, TemplateView):
    template_name = 'manager/dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.now()
        
        # 1. KPI Cơ bản
        context['total_users'] = User.objects.count()
        context['total_campaigns'] = FundraisingCampaign.objects.count()
        context['total_money'] = Donation.objects.filter(status='success').aggregate(Sum('amount'))['amount__sum'] or 0

        # 2. Tính tăng trưởng doanh thu (Tháng này vs Tháng trước)
        current_month_start = today.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        last_month_end = current_month_start - datetime.timedelta(seconds=1)
        last_month_start = last_month_end.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        this_month_money = Donation.objects.filter(status='success', created_at__gte=current_month_start).aggregate(Sum('amount'))['amount__sum'] or 0
        last_month_money = Donation.objects.filter(status='success', created_at__gte=last_month_start, created_at__lte=last_month_end).aggregate(Sum('amount'))['amount__sum'] or 0

        growth_percent = 0
        if last_month_money > 0:
            growth_percent = ((this_month_money - last_month_money) / last_month_money) * 100
        
        context['this_month_money'] = this_month_money
        context['growth_percent'] = round(growth_percent, 1)
        context['is_growth_positive'] = growth_percent >= 0

        # 3. Biểu đồ doanh thu 12 tháng
        one_year_ago = today - datetime.timedelta(days=365)
        monthly_donations = Donation.objects.filter(status='success', created_at__gte=one_year_ago).annotate(month=TruncMonth('created_at')).values('month').annotate(total=Sum('amount')).order_by('month')

        chart_money_labels = [item['month'].strftime("T%m/%Y") for item in monthly_donations]
        chart_money_data = [float(item['total']) for item in monthly_donations]

        context['chart_money_labels'] = json.dumps(chart_money_labels)
        context['chart_money_data'] = json.dumps(chart_money_data)

        # 4. Biểu đồ User Type
        user_types = UserProfile.objects.values('user_type').annotate(count=Count('id'))
        type_map = {'family': 'Gia đình', 'donor': 'Nhà hảo tâm', 'expert': 'Chuyên gia', 'volunteer': 'Tình nguyện viên', 'admin': 'Admin'}
        pie_labels = [type_map.get(item['user_type'], item['user_type']) for item in user_types]
        pie_data = [item['count'] for item in user_types]
        
        context['pie_user_labels'] = json.dumps(pie_labels)
        context['pie_user_data'] = json.dumps(pie_data)

        # 5. Pending Tasks (Việc cần làm)
        context['pending_profiles_count'] = PatientProfile.objects.filter(is_verified_by_admin=False).count()
        context['pending_campaigns_count'] = FundraisingCampaign.objects.filter(status='pending').count()
        context['pending_experts_count'] = UserProfile.objects.filter(user_type='expert', verification_status='pending').count()
        context['pending_posts_count'] = ForumPost.objects.filter(status='pending').count()
        context['pending_expenses_count'] = CampaignExpense.objects.filter(status='pending').count()
        
        context['total_pending_tasks'] = (
            context['pending_profiles_count'] + context['pending_campaigns_count'] + 
            context['pending_experts_count'] + context['pending_posts_count'] + 
            context['pending_expenses_count']
        )

        # 6. Top Lists
        context['top_donors'] = Donation.objects.filter(status='success').values('donor__username', 'donor__first_name', 'donor__last_name').annotate(total_donated=Sum('amount')).order_by('-total_donated')[:5]
        context['top_campaigns'] = FundraisingCampaign.objects.filter(status='active').order_by('-current_amount')[:5]

        return context


# ==============================================================================
# 2. QUẢN LÝ CỘNG ĐỒNG (COMMUNITY CRUD)
# ==============================================================================

# --- TOPIC ---
class TopicListView(AdminRequiredMixin, ListView):
    model = ForumTopic
    template_name = 'manager/community/topic_list.html'
    context_object_name = 'topics'
    paginate_by = 10  # Phân trang nếu danh sách dài

    def get_queryset(self):
        queryset = ForumTopic.objects.annotate(
            # Đếm tổng bài viết
            total_posts=Count('posts'),
            # Đếm bài viết đã xuất bản
            published_posts=Count('posts', filter=Q(posts__status='published')),
            # Đếm bài viết chờ duyệt (để admin chú ý)
            pending_posts=Count('posts', filter=Q(posts__status='pending'))
        )

        # 1. Tính năng Tìm kiếm
        search_query = self.request.GET.get('q')
        if search_query:
            queryset = queryset.filter(name__icontains=search_query)

        # 2. Tính năng Sắp xếp
        sort_by = self.request.GET.get('sort', 'name')
        if sort_by == 'posts_desc':
            queryset = queryset.order_by('-total_posts')
        elif sort_by == 'pending_desc':
            queryset = queryset.order_by('-pending_posts')
        else:
            queryset = queryset.order_by('name')
            
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # --- THỐNG KÊ TỔNG QUAN (STATS CARDS) ---
        today = timezone.now().date()
        
        stats = ForumPost.objects.aggregate(
            total_posts=Count('id'),
            total_pending=Count('id', filter=Q(status='pending')),
            posts_today=Count('id', filter=Q(created_at__date=today))
        )
        
        context['stats'] = {
            'total_topics': self.object_list.count(), # Lấy count của queryset hiện tại
            'total_posts': stats['total_posts'],
            'total_pending': stats['total_pending'],
            'posts_today': stats['posts_today'],
        }

        # --- DỮ LIỆU BIỂU ĐỒ (CHART.JS) ---
        # Lấy Top 5 chủ đề sôi nổi nhất để vẽ biểu đồ
        top_topics = self.get_queryset().order_by('-total_posts')[:5]
        chart_data = {
            'labels': [t.name for t in top_topics],
            'data': [t.total_posts for t in top_topics],
            'colors': [t.color for t in top_topics] # Dùng màu của chính chủ đề
        }
        context['chart_data_json'] = json.dumps(chart_data)
        
        # Giữ lại query tìm kiếm để hiển thị trên ô input
        context['search_query'] = self.request.GET.get('q', '')
        context['current_sort'] = self.request.GET.get('sort', 'name')
        
        return context

class TopicCreateView(AdminRequiredMixin, SuccessMessageMixin, CreateView):
    model = ForumTopic
    form_class = TopicForm
    template_name = 'manager/form_base.html'
    success_url = reverse_lazy('manager:topic_list')
    success_message = "Đã tạo chủ đề '%(name)s' thành công!"
    extra_context = {
        'title': 'Thêm Chủ đề Mới',
        'btn_label': 'Tạo chủ đề',
        'icon': 'plus-circle' 
    }

class TopicUpdateView(AdminRequiredMixin, SuccessMessageMixin, UpdateView):
    model = ForumTopic
    form_class = TopicForm
    template_name = 'manager/form_base.html'
    success_url = reverse_lazy('manager:topic_list')
    success_message = "Đã cập nhật chủ đề '%(name)s' thành công!"
    extra_context = {
        'title': 'Chỉnh sửa Chủ đề',
        'btn_label': 'Lưu thay đổi',
        'icon': 'edit'
    }

class TopicDeleteView(AdminRequiredMixin, DeleteView): # Sửa BaseDeleteView thành DeleteView chuẩn
    model = ForumTopic
    template_name = 'manager/confirm_delete.html' # Cần template xác nhận xóa
    success_url = reverse_lazy('manager:topic_list')
    context_object_name = 'topic'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Cảnh báo admin nếu xóa chủ đề có nhiều bài viết
        context['related_posts_count'] = self.object.posts.count()
        return context

# --- EVENT ---
class EventListView(AdminRequiredMixin, ListView):
    model = CommunityEvent
    template_name = 'manager/community/event_list.html'
    context_object_name = 'events'
    paginate_by = 15

    def get_queryset(self):
        now = timezone.now()
        queryset = CommunityEvent.objects.select_related('organizer').annotate(
            attendees_count=Count('attendees'),
            slots_left = ExpressionWrapper(
                F('max_attendees') - F('attendees_count'),
                output_field=IntegerField()
            )
        )

        # 1. Tính năng Tìm kiếm
        search_query = self.request.GET.get('q')
        if search_query:
            queryset = queryset.filter(
                Q(title__icontains=search_query) |
                Q(speaker__icontains=search_query) |
                Q(location__icontains=search_query)
            )

        # 2. Bộ lọc (Filters)
        event_type = self.request.GET.get('type')
        if event_type:
            queryset = queryset.filter(event_type=event_type)

        audience = self.request.GET.get('audience')
        if audience:
            queryset = queryset.filter(target_audience=audience)

        status = self.request.GET.get('status')
        if status == 'upcoming':
            queryset = queryset.filter(start_time__gt=now).order_by('start_time')
        elif status == 'past':
            queryset = queryset.filter(end_time__lt=now).order_by('-end_time')
        elif status == 'full':
            # Lọc sự kiện sắp diễn ra VÀ đã full
            queryset = queryset.filter(start_time__gt=now, attendees_count__gte=F('max_attendees'))

        # 3. Sắp xếp (Sort)
        sort_by = self.request.GET.get('sort', '-start_time')
        if sort_by == 'popular':
            queryset = queryset.order_by('-attendees_count')
        elif sort_by == 'soon':
            # Đảm bảo chỉ sắp xếp những sự kiện trong tương lai
            queryset = queryset.filter(start_time__gt=now).order_by('start_time')
        else:
            queryset = queryset.order_by(sort_by)
            
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        now = timezone.now()
        next_7_days = now + timedelta(days=7) # Tính ngày trong Python

        # Bước 1: Annotate queryset để có trường 'attendees_count'
        stats_qs = CommunityEvent.objects.annotate(
            attendees_count=Count('attendees') 
        )
        
        # Bước 2: Thực hiện Aggregate
        stats = stats_qs.aggregate(
            total_events=Count('id'),
            # Đếm sự kiện sắp diễn ra (dùng giá trị Python 'next_7_days')
            upcoming_soon=Count('id', filter=Q(start_time__range=(now, next_7_days))),
            
            # Đếm sự kiện đã full (Dùng trường đã annotate 'attendees_count')
            fully_booked=Count('id', filter=Q(
                start_time__gt=now, 
                attendees_count__gte=F('max_attendees')
            )),
            
            # Sự kiện trực tuyến
            online_count=Count('id', filter=Q(event_type='online'))
        )
        
        context['audience_choices'] = dict(AUDIENCE_CHOICES)
        context['event_type_choices'] = dict(self.model.EVENT_TYPE_CHOICES)
        
        context['stats'] = {
            'total_events': stats['total_events'],
            'upcoming_soon': stats['upcoming_soon'],
            'fully_booked': stats['fully_booked'],
            'online_count': stats['online_count'],
        }

        # --- BIỂU ĐỒ (DỮ LIỆU ĐĂNG KÝ THEO ĐỐI TƯỢNG) ---
        # Đếm tổng số lượng người đăng ký theo từng đối tượng mục tiêu (chỉ đếm event có người đăng ký)
        chart_data = self.model.objects.filter(attendees__isnull=False).values('target_audience').annotate(
            total_attendees=Count('attendees', distinct=True) # Đếm số lượng attendees duy nhất
        ).order_by('-total_attendees')

        context['chart_data'] = {
            'labels': [dict(AUDIENCE_CHOICES).get(item['target_audience'], 'Khác') for item in chart_data],
            'data': [item['total_attendees'] for item in chart_data]
        }
        context['chart_data_json'] = json.dumps(context['chart_data'])
        
        # Giữ lại query để hiển thị trên input
        context['search_query'] = self.request.GET.get('q', '')
        context['current_sort'] = self.request.GET.get('sort', '-start_time')
        context['current_type'] = self.request.GET.get('type', '')
        context['current_audience'] = self.request.GET.get('audience', '')
        context['current_status'] = self.request.GET.get('status', '')
        
        return context


class EventCreateView(AdminRequiredMixin, SuccessMessageMixin, CreateView):
    model = CommunityEvent
    form_class = EventForm
    template_name = 'manager/form_base.html'
    success_url = reverse_lazy('manager:event_list')
    success_message = "Sự kiện '%(title)s' đã được tạo thành công!"
    extra_context = {
        'title': 'Tạo Sự kiện Cộng đồng Mới',
        'btn_label': 'Lên lịch Sự kiện',
        'icon': 'calendar-plus'
    }

class EventUpdateView(AdminRequiredMixin, SuccessMessageMixin, UpdateView):
    model = CommunityEvent
    form_class = EventForm
    template_name = 'manager/form_base.html'
    success_url = reverse_lazy('manager:event_list')
    success_message = "Đã cập nhật sự kiện '%(title)s' thành công."
    extra_context = {
        'title': 'Chỉnh sửa Sự kiện',
        'btn_label': 'Lưu thay đổi',
        'icon': 'calendar-check'
    }

# Sử dụng DeleteView chuẩn và thêm AdminRequiredMixin
class EventDeleteView(AdminRequiredMixin, DeleteView):
    model = CommunityEvent
    template_name = 'manager/confirm_delete.html' # Cần template xác nhận xóa
    success_url = reverse_lazy('manager:event_list')
    context_object_name = 'event'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Cảnh báo admin nếu xóa sự kiện có người đăng ký
        context['related_attendees_count'] = self.object.attendees.count()
        return context

# --- GROUP ---
class CommunityGroupListView(AdminRequiredMixin, ListView):
    model = CommunityGroup
    template_name = 'manager/community/group_list.html'
    context_object_name = 'groups'
    paginate_by = 15

    def get_queryset(self):
        queryset = CommunityGroup.objects.annotate(
            # Đếm thành viên đã được duyệt
            approved_member_count=Count('groupmember', filter=Q(groupmember__status='approved')),
            # Đếm thành viên đang chờ duyệt (Quan trọng cho Admin)
            pending_member_count=Count('groupmember', filter=Q(groupmember__status='pending'))
        ).select_related('created_by')

        # 1. Tính năng Tìm kiếm
        search_query = self.request.GET.get('q')
        if search_query:
            queryset = queryset.filter(
                Q(name__icontains=search_query) |
                Q(description__icontains=search_query)
            )

        # 2. Bộ lọc (Filters)
        privacy = self.request.GET.get('privacy')
        if privacy:
            queryset = queryset.filter(privacy=privacy)

        official = self.request.GET.get('official')
        if official in ['true', 'false']:
            queryset = queryset.filter(is_official=(official == 'true'))

        audience = self.request.GET.get('audience')
        if audience:
            queryset = queryset.filter(target_audience=audience)

        # 3. Sắp xếp (Sort)
        sort_by = self.request.GET.get('sort', '-created_at')
        if sort_by == 'members_desc':
            queryset = queryset.order_by('-approved_member_count')
        elif sort_by == 'pending_desc':
            queryset = queryset.order_by('-pending_member_count')
        else:
            queryset = queryset.order_by(sort_by)
            
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # --- THỐNG KÊ TỔNG QUAN (STATS CARDS) ---
        stats = CommunityGroup.objects.aggregate(
            total_groups=Count('id'),
            # Nhóm Riêng tư
            private_count=Count('id', filter=Q(privacy='private')),
            # Nhóm Chính thức
            official_count=Count('id', filter=Q(is_official=True)),
            # Tổng thành viên đang chờ duyệt (trên TẤT CẢ nhóm)
            total_pending_members=Count('groupmember', filter=Q(groupmember__status='pending'))
        )
        

        most_pending_group = CommunityGroup.objects.annotate(
            pending_count=Count('groupmember', filter=Q(groupmember__status='pending'))
        ).filter(pending_count__gt=0).order_by('-pending_count').values('pk').first()

        context['most_pending_pk'] = most_pending_group['pk'] if most_pending_group else None
        # Lấy thông tin Choices
        context['audience_choices'] = dict(AUDIENCE_CHOICES)
        context['privacy_choices'] = dict(CommunityGroup.PRIVACY_CHOICES)

        context['stats'] = {
            'total_groups': stats['total_groups'],
            'private_count': stats['private_count'],
            'official_count': stats['official_count'],
            'total_pending_members': stats['total_pending_members'],
        }

        # --- BIỂU ĐỒ (Phân bổ Nhóm theo Đối tượng Mục tiêu) ---
        chart_data = self.model.objects.values('target_audience').annotate(
            group_count=Count('id')
        ).order_by('-group_count')

        context['chart_data'] = {
            'labels': [dict(AUDIENCE_CHOICES).get(item['target_audience'], 'Khác') for item in chart_data],
            'data': [item['group_count'] for item in chart_data]
        }
        context['chart_data_json'] = json.dumps(context['chart_data'])
        
        # Giữ lại query để hiển thị trên input
        context['search_query'] = self.request.GET.get('q', '')
        context['current_sort'] = self.request.GET.get('sort', '-created_at')
        context['current_privacy'] = self.request.GET.get('privacy', '')
        context['current_official'] = self.request.GET.get('official', '')
        context['current_audience'] = self.request.GET.get('audience', '')
        
        return context

class GroupCreateView(AdminRequiredMixin, SuccessMessageMixin, CreateView):
    model = CommunityGroup
    form_class = GroupForm
    template_name = 'manager/form_base.html'
    success_url = reverse_lazy('manager:group_list')
    success_message = "Đã tạo nhóm '%(name)s' thành công!"
    extra_context = {
        'title': 'Thêm Nhóm Cộng đồng Mới',
        'btn_label': 'Tạo Nhóm',
        'icon': 'users-plus'
    }

class GroupUpdateView(AdminRequiredMixin, SuccessMessageMixin, UpdateView):
    model = CommunityGroup
    form_class = GroupForm
    template_name = 'manager/form_base.html'
    success_url = reverse_lazy('manager:group_list')
    success_message = "Đã cập nhật thông tin nhóm '%(name)s'."
    extra_context = {
        'title': 'Cấu hình Nhóm',
        'btn_label': 'Lưu thay đổi',
        'icon': 'user-cog'
    }

class GroupDeleteView(AdminRequiredMixin, DeleteView):
    model = CommunityGroup
    template_name = 'manager/confirm_delete.html' 
    success_url = reverse_lazy('manager:group_list')
    context_object_name = 'group'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Cảnh báo admin nếu xóa nhóm có thành viên và bài viết
        context['member_count'] = self.object.groupmember_set.count() # Số lượng GroupMember (bao gồm cả pending)
        context['post_count'] = self.object.posts.count() # Số lượng bài viết trong nhóm
        return context
    

# --- QUẢN LÝ THÀNH VIÊN NHÓM (GROUP MEMBERS) ---
class GroupMemberPendingListView(AdminRequiredMixin, ListView):
    """
    Hiển thị danh sách thành viên chờ duyệt của một nhóm cụ thể
    """
    model = GroupMember
    template_name = 'manager/community/group_members.html'
    context_object_name = 'pending_members'
    paginate_by = 20

    def get_queryset(self):
        # 1. Lấy ID nhóm từ URL
        group_pk = self.kwargs.get('pk')
        self.group = get_object_or_404(CommunityGroup, pk=group_pk)
        
        # 2. Lọc các thành viên có status = 'pending'
        queryset = GroupMember.objects.filter(
            group=self.group, 
            status='pending'
        ).select_related('user')
        
        # 3. Thêm tìm kiếm (tùy chọn)
        search_query = self.request.GET.get('q')
        if search_query:
            queryset = queryset.filter(user__username__icontains=search_query)

        return queryset.order_by('joined_at') # Sắp xếp theo thời gian đăng ký

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['group'] = self.group
        context['title'] = f"Kiểm duyệt Thành viên: {self.group.name}"
        context['total_pending'] = self.get_queryset().count() # Số lượng đang chờ
        # Tổng số thành viên đã duyệt
        context['total_approved'] = GroupMember.objects.filter(group=self.group, status='approved').count()
        context['search_query'] = self.request.GET.get('q', '')
        return context


@require_POST
def group_member_action(request, pk, action):
    """
    Hàm xử lý duyệt/từ chối/chặn thành viên nhóm
    pk: ID của GroupMember
    action: 'approve', 'reject', 'ban'
    """
    member = get_object_or_404(GroupMember, pk=pk)
    group_slug = member.group.slug # Để redirect về trang chi tiết nhóm nếu cần

    if action == 'approve':
        member.status = 'approved'
        success_message = f"Đã duyệt thành viên {member.user.username} vào nhóm {member.group.name}."
    elif action == 'reject':
        # Reject: Xóa GroupMember khỏi database
        member.delete()
        success_message = f"Đã từ chối yêu cầu của {member.user.username}."
        return HttpResponseRedirect(reverse_lazy('manager:group_members_pending', kwargs={'pk': member.group.pk}))
    elif action == 'ban':
        member.status = 'banned'
        success_message = f"Đã chặn {member.user.username} khỏi nhóm {member.group.name}."
    else:
        success_message = "Hành động không hợp lệ."
        # Quay lại trang danh sách chờ duyệt
        return HttpResponseRedirect(reverse_lazy('manager:group_members_pending', kwargs={'pk': member.group.pk}))

    member.save()
    # Thêm thông báo flash message (cần import messages)
    # messages.success(request, success_message) 

    # Quay lại trang danh sách chờ duyệt
    return HttpResponseRedirect(reverse_lazy('manager:group_members_pending', kwargs={'pk': member.group.pk}))

# --- POST APPROVAL & MANAGEMENT ---
class PostListView(AdminRequiredMixin, ListView):
    """View danh sách tất cả bài viết hoặc lọc theo status, topic, group"""
    model = ForumPost
    template_name = 'manager/community/post_list.html'
    context_object_name = 'posts'
    paginate_by = 20
    
    def get_queryset(self):
        # Annotate số lượng likes và comments
        qs = ForumPost.objects.annotate(
            like_count=Count('likes', distinct=True),
            comment_count=Count('comments', distinct=True)
        ).select_related('author', 'group', 'topic').order_by('-is_pinned', '-created_at')

        # 1. Lọc theo Status (từ URL param)
        status = self.kwargs.get('status') or self.request.GET.get('status')
        if status and status != 'all':
            qs = qs.filter(status=status)

        # 2. Lọc theo Topic/Group (từ URL param)
        topic_pk = self.request.GET.get('topic')
        if topic_pk:
            qs = qs.filter(topic__pk=topic_pk)
            self.current_topic = get_object_or_404(ForumTopic, pk=topic_pk)
        else:
            self.current_topic = None

        group_pk = self.request.GET.get('group')
        if group_pk:
            qs = qs.filter(group__pk=group_pk)
            self.current_group = get_object_or_404(CommunityGroup, pk=group_pk)
        else:
            self.current_group = None

        # 3. Tìm kiếm
        search_query = self.request.GET.get('q')
        if search_query:
            qs = qs.filter(
                Q(title__icontains=search_query) |
                Q(content__icontains=search_query) |
                Q(author__username__icontains=search_query)
            )
            
        # 4. Sắp xếp (Sort)
        sort_by = self.request.GET.get('sort', '-created_at')
        if sort_by == 'likes_desc':
            qs = qs.order_by('-like_count')
        elif sort_by == 'views_desc':
            qs = qs.order_by('-views')
        else:
             qs = qs.order_by('-is_pinned', sort_by) # Ưu tiên bài ghim
            
        return qs
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # --- THỐNG KÊ TỔNG QUAN (STATS CARDS) ---
        stats = ForumPost.objects.aggregate(
            total=Count('id'),
            published=Count('id', filter=Q(status='published')),
            pending=Count('id', filter=Q(status='pending')),
            rejected=Count('id', filter=Q(status='rejected')),
            pinned=Count('id', filter=Q(is_pinned=True))
        )
        
        context['stats'] = stats
        
        # --- BIỂU ĐỒ (Phân bổ theo Status) ---
        chart_data = {
            'labels': ['Đã Xuất Bản', 'Chờ Duyệt', 'Từ Chối', 'Nháp/Khác'],
            'data': [
                stats['published'], 
                stats['pending'], 
                stats['rejected'], 
                stats['total'] - stats['published'] - stats['pending'] - stats['rejected']
            ]
        }
        context['chart_data_json'] = json.dumps(chart_data)

        # --- Dữ liệu cho Filters ---
        context['current_status'] = self.kwargs.get('status') or self.request.GET.get('status', 'all')
        context['current_topic'] = self.current_topic
        context['current_group'] = self.current_group
        context['search_query'] = self.request.GET.get('q', '')
        context['current_sort'] = self.request.GET.get('sort', '-created_at')
        
        # Tải danh sách Topics và Groups cho bộ lọc dropdown
        context['topics'] = ForumTopic.objects.all().order_by('name')
        context['groups'] = CommunityGroup.objects.all().order_by('name')
        
        return context

class PostDeleteView(AdminRequiredMixin, DeleteView):
    model = ForumPost
    template_name = 'manager/confirm_delete.html' 
    success_url = reverse_lazy('manager:post_list')
    context_object_name = 'post'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['comment_count'] = self.object.comments.count()
        return context

def approve_reject_post(request, pk, action):
    if not request.user.is_staff: return redirect('manager:dashboard')
    post = get_object_or_404(ForumPost, pk=pk)
    
    if action == 'approve':
        post.status = 'published'
        post.save()
        messages.success(request, f"Đã duyệt bài: {post.title}")
        Notification.objects.create(sender=request.user, recipient=post.author, title="Bài viết được duyệt", message=f"Bài viết '{post.title}' đã được đăng.", link=f"/community/post/{post.slug}/", notification_type='system')
    elif action == 'reject':
        post.status = 'rejected'
        post.save()
        messages.warning(request, f"Đã từ chối bài: {post.title}")
        Notification.objects.create(sender=request.user, recipient=post.author, title="Bài viết bị từ chối", message=f"Bài viết '{post.title}' bị từ chối do vi phạm quy tắc.", notification_type='system')
    
    return redirect(request.META.get('HTTP_REFERER', 'manager:post_list'))

@require_POST
def post_pin_action(request, pk, action):
    if not request.user.is_staff: return redirect('manager:dashboard')
    post = get_object_or_404(ForumPost, pk=pk)
    
    if action == 'pin':
        post.is_pinned = True
        messages.success(request, f"Đã ghim bài: {post.title}")
    elif action == 'unpin':
        post.is_pinned = False
        messages.warning(request, f"Đã bỏ ghim bài: {post.title}")
    
    post.save()
    return redirect(request.META.get('HTTP_REFERER', 'manager:post_list'))

# --- COMMENT & FOLLOW ---
class CommentManagerView(AdminRequiredMixin, ListView):
    model = PostComment
    template_name = 'manager/community/comment_list.html'
    context_object_name = 'comments'
    paginate_by = 20
    
    def get_queryset(self):
        # Annotate số lượng replies (bình luận con)
        qs = PostComment.objects.annotate(
            reply_count=Count('replies')
        ).select_related('author', 'post').order_by('-created_at')

        # 1. Lọc chỉ lấy bình luận gốc (parent=None)
        parent_only = self.request.GET.get('parent_only', 'false')
        if parent_only == 'true':
            qs = qs.filter(parent__isnull=True)
            
        # 2. Tìm kiếm
        search_query = self.request.GET.get('q')
        if search_query:
            qs = qs.filter(
                Q(content__icontains=search_query) |
                Q(author__username__icontains=search_query) |
                Q(post__title__icontains=search_query)
            )
            
        # 3. Lọc theo Post ID
        post_pk = self.request.GET.get('post')
        if post_pk:
            qs = qs.filter(post__pk=post_pk)

        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # --- THỐNG KÊ TỔNG QUAN ---
        total_comments = PostComment.objects.count()
        
        # Tổng bình luận con
        total_replies = PostComment.objects.filter(parent__isnull=False).count()
        
        # Bình luận gần đây (7 ngày)
        last_7_days = timezone.now() - timedelta(days=7)
        new_comments = PostComment.objects.filter(created_at__gte=last_7_days).count()
        
        context['stats'] = {
            'total_comments': total_comments,
            'total_parent_comments': total_comments - total_replies,
            'total_replies': total_replies,
            'new_comments_7d': new_comments,
        }
        
        context['search_query'] = self.request.GET.get('q', '')
        context['current_post_pk'] = self.request.GET.get('post')
        context['parent_only'] = self.request.GET.get('parent_only', 'false')
        
        return context

def delete_comment(request, pk):
    if not request.user.is_staff: return redirect('manager:dashboard')
    get_object_or_404(PostComment, pk=pk).delete()
    messages.warning(request, "Đã xóa bình luận vi phạm.")
    return redirect('manager:comment_list')

class UserFollowManagerView(AdminRequiredMixin, ListView):
    model = UserFollow
    template_name = 'manager/community/follow_list.html'
    context_object_name = 'follows'
    paginate_by = 20
    
    def get_queryset(self):
        qs = UserFollow.objects.select_related('follower', 'followed_user').order_by('-created_at')

        # 1. Tìm kiếm theo tên người theo dõi/được theo dõi
        search_query = self.request.GET.get('q')
        if search_query:
            qs = qs.filter(
                Q(follower__username__icontains=search_query) |
                Q(followed_user__username__icontains=search_query)
            )
            
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # --- THỐNG KÊ TỔNG QUAN ---
        total_follows = UserFollow.objects.count()
        
        # Người dùng có nhiều người theo dõi nhất
        top_followed = User.objects.annotate(
            follower_count=Count('followers')
        ).order_by('-follower_count')[:1].first()
        
        context['stats'] = {
            'total_follows': total_follows,
            'unique_followers': UserFollow.objects.values('follower').distinct().count(),
            'unique_followed': UserFollow.objects.values('followed_user').distinct().count(),
            'top_followed': top_followed,
        }
        
        context['search_query'] = self.request.GET.get('q', '')
        
        return context


# ==============================================================================
# 3. QUẢN LÝ GÂY QUỸ (FUNDRAISING CRUD & LOGIC)
# ==============================================================================

# --- CAMPAIGN ---
class CampaignListView(AdminRequiredMixin, ListView):
    """
    Giữ nguyên tên: CampaignListView
    Nâng cấp: Biến thành Dashboard với thống kê tiền và biểu đồ.
    """
    model = FundraisingCampaign
    template_name = 'manager/fundraising/campaign_list.html'
    context_object_name = 'campaigns'
    paginate_by = 10

    def get_queryset(self):
        # Tối ưu query (select_related)
        qs = FundraisingCampaign.objects.select_related('profile', 'profile__family_user').order_by('-created_at')
        
        # Tìm kiếm & Lọc
        status = self.request.GET.get('status')
        keyword = self.request.GET.get('q')

        if status:
            qs = qs.filter(status=status)
        if keyword:
            qs = qs.filter(title__icontains=keyword)
        
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # --- LOGIC THỐNG KÊ (CARD STATS) ---
        # Tính toán 1 lần truy vấn DB để lấy số liệu tổng quan
        stats = FundraisingCampaign.objects.aggregate(
            total_campaigns=Count('id'),
            total_pending=Count('id', filter=Q(status='pending')), # Chờ duyệt
            total_active=Count('id', filter=Q(status='active')),   # Đang chạy
            total_raised=Sum('current_amount'),                    # Tổng tiền hiển thị
        )

        # Thống kê tiền thực nhận (đã thanh toán thành công qua cổng thanh toán)
        real_money = Donation.objects.filter(is_paid=True).aggregate(sum=Sum('amount'))['sum'] or 0
        
        # Đếm số yêu cầu giải ngân đang chờ (Cần xử lý gấp)
        pending_payouts = CampaignExpense.objects.filter(status='pending').count()

        context['stats'] = {
            **stats,
            'real_money': real_money,
            'pending_payouts': pending_payouts
        }

        # --- LOGIC BIỂU ĐỒ (CHART JS) ---
        # Lấy dữ liệu Donation trong 30 ngày gần nhất
        last_30_days = timezone.now() - timedelta(days=30)
        chart_data_qs = Donation.objects.filter(
            is_paid=True, 
            created_at__gte=last_30_days
        ).annotate(
            day=TruncDay('created_at')
        ).values('day').annotate(
            total=Sum('amount')
        ).order_by('day')

        # Format dữ liệu để ném vào <script> ở template
        chart_labels = [x['day'].strftime('%d/%m') for x in chart_data_qs]
        chart_values = [float(x['total']) for x in chart_data_qs]

        context['chart_json'] = json.dumps({
            'labels': chart_labels,
            'data': chart_values
        })

        return context

class CampaignUpdateView(AdminRequiredMixin, SuccessMessageMixin, UpdateView):
    """
    Giữ nguyên tên: CampaignUpdateView
    Nâng cấp: Load thêm danh sách Donation, Expenses để quản lý "tất tần tật" tại đây.
    """
    model = FundraisingCampaign
    form_class = CampaignSettingsForm
    template_name = 'manager/form_base.html' # Hoặc 'manager/fundraising/campaign_detail.html'
    success_url = reverse_lazy('manager:campaign_list')
    success_message = "Cập nhật thông tin chiến dịch thành công."
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        campaign = self.object

        # 1. Danh sách ủng hộ (Top 20 gần nhất)
        context['donations'] = campaign.donations.filter(is_paid=True).order_by('-created_at')[:20]

        # 2. Quản lý Giải ngân (Chia làm 3 loại để dễ duyệt)
        expenses = campaign.expenses.select_related('verifier', 'approver').order_by('-date')
        
        context['expenses_pending'] = expenses.filter(status='pending')   # Cần Maker check
        context['expenses_verified'] = expenses.filter(status='verified') # Cần Checker approve
        context['expenses_history'] = expenses.exclude(status__in=['pending', 'verified']) # Lịch sử

        # 3. Chứng từ minh bạch (Post Verification)
        context['verifications'] = campaign.verifications.all().order_by('-uploaded_at')

        # 4. Tính toán số dư khả dụng
        # Logic: Tiền hiện có - Tiền đã giải ngân (Approved) - Tiền đang chờ giải ngân (Pending/Verified)
        blocked_amount = expenses.filter(status__in=['pending', 'verified']).aggregate(sum=Sum('amount'))['sum'] or 0
        context['available_balance'] = campaign.current_amount - campaign.total_spent - blocked_amount

        context['title'] = f"Quản lý: {campaign.title}"
        return context
    

def approve_reject_campaign(request, pk):
    """
    Giữ nguyên tên.
    Nâng cấp: Thêm logic Notification và validation chặt chẽ hơn.
    """
    if not request.user.is_staff or request.method != 'POST':
        return redirect('manager:dashboard')
   
    campaign = get_object_or_404(FundraisingCampaign, pk=pk)
    action = request.POST.get('action')
    reason = request.POST.get('reason', '') # Lý do từ chối/hủy

    if action == 'approve':
        if campaign.status == 'draft':
             messages.error(request, "Không thể duyệt bản nháp chưa hoàn thiện.")
        else:
            campaign.status = 'active'
            campaign.save()
            messages.success(request, f"Đã duyệt chiến dịch: {campaign.title}")
            
            # Gửi thông báo
            Notification.objects.create(
                sender=request.user, 
                recipient=campaign.profile.family_user, 
                title="Chiến dịch đã được duyệt!", 
                message=f"Chiến dịch '{campaign.title}' đã bắt đầu kêu gọi quyên góp.", 
                link=f"/fundraising/campaign/{campaign.id}/",
                notification_type='system'
            )

    elif action == 'reject':
        campaign.status = 'rejected'
        campaign.save()
        messages.warning(request, f"Đã từ chối chiến dịch: {campaign.title}")
        
        Notification.objects.create(
            sender=request.user, 
            recipient=campaign.profile.family_user, 
            title="Chiến dịch bị từ chối", 
            message=f"Lý do: {reason}", 
            notification_type='system'
        )
    
    elif action == 'close': # Thêm logic đóng chiến dịch thủ công
        campaign.status = 'closed'
        campaign.save()
        messages.info(request, "Đã đóng chiến dịch.")

    # Quay lại trang chi tiết (UpdateView) thay vì ra List
    return redirect('manager:campaign_edit', pk=campaign.pk)
 
# --- EXPENSE (MAKER-CHECKER + CRUD) ---
class ExpenseListView(AdminRequiredMixin, ListView):
    model = CampaignExpense
    template_name = 'manager/fundraising/expense_list.html'
    context_object_name = 'expenses'
    paginate_by = 15

    def get_queryset(self):
        # Eager load campaign và các user liên quan để tối ưu query
        qs = CampaignExpense.objects.select_related('campaign', 'verifier', 'approver').order_by('-date', '-created_at')

        # 1. Lọc theo Trạng thái (Tabs)
        self.status = self.request.GET.get('status', 'pending')
        if self.status:
            qs = qs.filter(status=self.status)

        # 2. Lọc theo Chiến dịch cụ thể (Nếu click từ trang chi tiết chiến dịch)
        self.campaign_id = self.request.GET.get('campaign_id')
        if self.campaign_id:
            qs = qs.filter(campaign_id=self.campaign_id)

        # 3. Tìm kiếm từ khóa
        self.q = self.request.GET.get('q')
        if self.q:
            qs = qs.filter(
                Q(title__icontains=self.q) | 
                Q(campaign__title__icontains=self.q)
            )

        return qs
    
    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        
        # Thống kê số lượng để hiển thị Badge trên Tabs
        # Nếu đang lọc theo campaign thì chỉ đếm của campaign đó
        base_qs = CampaignExpense.objects.all()
        if self.campaign_id:
            base_qs = base_qs.filter(campaign_id=self.campaign_id)

        ctx['pending_count'] = base_qs.filter(status='pending').count()
        ctx['verified_count'] = base_qs.filter(status='verified').count()
        
        # Truyền lại các tham số lọc để giữ trạng thái khi phân trang
        ctx['current_status'] = self.status
        ctx['current_campaign_id'] = self.campaign_id
        return ctx

# ==============================================================================
# 2. TẠO & SỬA CHI TIÊU (CRUD)
# ==============================================================================
class ExpenseCreateView(AdminRequiredMixin, SuccessMessageMixin, CreateView):
    model = CampaignExpense
    form_class = ExpenseForm
    template_name = 'manager/form_base.html'
    success_message = "Đã tạo khoản chi mới thành công."
    extra_context = {'title': 'Tạo Khoản Chi'}

    def get_form_kwargs(self):
        """
        Truyền campaign_context vào Form để check số dư.
        Lấy campaign_id từ URL (VD: /expenses/add/?campaign_id=5)
        """
        kwargs = super().get_form_kwargs()
        campaign_id = self.request.GET.get('campaign_id')
        if campaign_id:
            campaign = get_object_or_404(FundraisingCampaign, pk=campaign_id)
            kwargs['campaign_context'] = campaign
        return kwargs

    def get_success_url(self):
        # Nếu tạo từ trang detail campaign, quay lại đó. Nếu không về list chung.
        campaign_id = self.request.GET.get('campaign_id')
        if campaign_id:
            return reverse('manager:campaign_edit', args=[campaign_id])
        return reverse_lazy('manager:expense_list')

    def form_valid(self, form):
        # Nếu form không có field campaign (do bị ẩn), phải gán thủ công ở đây
        if not form.instance.campaign_id:
             campaign_id = self.request.GET.get('campaign_id')
             if campaign_id:
                 form.instance.campaign_id = campaign_id
             else:
                 # Trường hợp hy hữu: Tạo expense mà không chọn campaign
                 # (Thường ta sẽ bắt buộc chọn campaign ở bước trước)
                 form.add_error(None, "Vui lòng chọn chiến dịch trước khi tạo khoản chi.")
                 return self.form_invalid(form)
        return super().form_valid(form)


class ExpenseUpdateView(AdminRequiredMixin, SuccessMessageMixin, UpdateView):
    model = CampaignExpense
    form_class = ExpenseForm
    template_name = 'manager/form_base.html'
    success_message = "Đã cập nhật thông tin khoản chi."
    extra_context = {'title': 'Sửa Khoản Chi'}

    def get_form_kwargs(self):
        """Truyền campaign của object hiện tại vào form để check số dư"""
        kwargs = super().get_form_kwargs()
        # self.object đã được load bởi UpdateView
        if self.object and self.object.campaign:
            kwargs['campaign_context'] = self.object.campaign
        return kwargs

    def get_success_url(self):
        # Quay lại trang trước đó (thường là List hoặc Campaign Detail)
        return self.request.META.get('HTTP_REFERER', reverse_lazy('manager:expense_list'))


class ExpenseDeleteView(BaseDeleteView):
    model = CampaignExpense
    success_url = reverse_lazy('manager:expense_list')


# ==============================================================================
# 3. EXPENSE ACTIONS (MAKER-CHECKER LOGIC)
# ==============================================================================

@login_required
@user_passes_test(is_staff_check)
@require_POST
def verify_expense_action(request, pk):
    """
    [MAKER] Kiểm tra hóa đơn & chứng từ
    Yêu cầu: User là Staff, Expense đang Pending.
    """
    next_url = request.META.get('HTTP_REFERER', reverse('manager:expense_list'))

    try:
        with transaction.atomic():
            # 1. Lock DB row để tránh race condition
            expense = CampaignExpense.objects.select_for_update().get(pk=pk)

            # 2. Validate
            if expense.status != 'pending':
                messages.warning(request, f"Khoản chi '{expense.title}' không ở trạng thái chờ duyệt.")
            else:
                # 3. Update
                expense.status = 'verified'
                expense.verifier = request.user
                
                # Lưu ghi chú nếu có
                note = request.POST.get('note', '').strip()
                if note:
                    expense.note = note
                
                expense.save()
                messages.success(request, f"✅ Đã xác thực chứng từ: {expense.title}")

    except CampaignExpense.DoesNotExist:
        messages.error(request, "Không tìm thấy khoản chi.")
    except Exception as e:
        messages.error(request, f"Lỗi hệ thống: {e}")

    return redirect(next_url)


@login_required
@user_passes_test(is_staff_check)
@require_POST
def approve_payout_action(request, pk):
    """
    [CHECKER] Duyệt chi & Chuyển tiền (Payout)
    Yêu cầu: Status=Verified, Verifier != Approver
    """
    next_url = request.META.get('HTTP_REFERER', reverse('manager:expense_list'))

    try:
        with transaction.atomic():
            # 1. Lock DB row
            expense = CampaignExpense.objects.select_for_update().get(pk=pk)

            # 2. Validate Trạng thái
            if expense.status != 'verified':
                messages.error(request, "❌ Khoản chi chưa được xác thực (Verify) hoặc đã được xử lý.")
                return redirect(next_url)

            # 3. Validate Maker-Checker (Chặn người kiểm tra tự duyệt tiền)
            if expense.verifier == request.user and not request.user.is_superuser:
                messages.error(request, "⛔ VI PHẠM NGUYÊN TẮC: Bạn là người kiểm tra hồ sơ này. Cần Admin khác duyệt chi!")
                return redirect(next_url)

            # 4. Gọi Service chuyển tiền (Mock hoặc Real)
            success, msg = execute_payout_transaction(expense)

            if success:
                expense.status = 'approved'
                expense.approver = request.user
                expense.save()
                
                messages.success(request, f"💸 Giải ngân thành công: {expense.amount:,.0f} đ")
                
                # Gửi thông báo cho gia đình
                if expense.campaign.profile and expense.campaign.profile.family_user:
                    Notification.objects.create(
                        sender=request.user, 
                        recipient=expense.campaign.profile.family_user, 
                        title="Tiền đã được chuyển", 
                        message=f"Khoản chi '{expense.title}' ({expense.amount:,.0f}đ) đã được giải ngân thành công.", 
                        notification_type='system'
                    )
            else:
                messages.error(request, f"⚠️ Lỗi Ngân hàng: {msg}")

    except CampaignExpense.DoesNotExist:
        messages.error(request, "Không tìm thấy khoản chi.")
    except Exception as e:
        messages.error(request, f"Lỗi hệ thống: {e}")

    return redirect(next_url)

# --- DONATION ---
class DonationListView(AdminRequiredMixin, ListView):
    model = Donation
    template_name = 'manager/fundraising/donation_list.html'
    context_object_name = 'donations'
    paginate_by = 20  # Hiển thị 20 dòng mỗi trang

    def get_queryset(self):
        # Eager load campaign để tránh N+1 query
        qs = Donation.objects.select_related('campaign', 'donor').order_by('-created_at')

        # --- Filter Logic ---
        self.q = self.request.GET.get('q', '').strip()
        self.date_from = self.request.GET.get('date_from')
        self.date_to = self.request.GET.get('date_to')
        self.status = self.request.GET.get('status')

        # Lọc theo từ khóa
        if self.q:
            qs = qs.filter(
                Q(order_id__icontains=self.q) | 
                Q(donor_name__icontains=self.q) |
                Q(campaign__title__icontains=self.q)
            )
        
        # Lọc theo ngày (Chỉ lọc nếu giá trị không rỗng)
        if self.date_from:
            qs = qs.filter(created_at__date__gte=self.date_from)
        if self.date_to:
            qs = qs.filter(created_at__date__lte=self.date_to)
            
        # Lọc theo trạng thái
        if self.status:
            qs = qs.filter(status=self.status)

        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Tính tổng tiền của các record ĐANG LỌC
        # self.object_list chứa danh sách đã lọc (trước khi phân trang)
        total_filtered = self.object_list.aggregate(Sum('amount'))['amount__sum'] or 0
        
        context['total_amount'] = total_filtered
        
        # Tạo chuỗi param để giữ bộ lọc khi chuyển trang hoặc export
        params = []
        if self.q: params.append(f"q={self.q}")
        if self.status: params.append(f"status={self.status}")
        if self.date_from: params.append(f"date_from={self.date_from}")
        if self.date_to: params.append(f"date_to={self.date_to}")
        
        context['filter_params'] = f"&{'&'.join(params)}" if params else ""
        
        return context

    # --- TÍNH NĂNG XUẤT CSV ---
    def render_to_response(self, context, **response_kwargs):
        """Override để kiểm tra nếu user muốn export CSV"""
        if self.request.GET.get('export') == 'csv':
            return self.export_csv(self.get_queryset())
        return super().render_to_response(context, **response_kwargs)

    def export_csv(self, queryset):
        """
        Sử dụng StreamingHttpResponse để xuất file lớn an toàn memory
        """
        class Echo:
            """Một class giả lập file-like object để streaming"""
            def write(self, value):
                return value

        pseudo_buffer = Echo()
        writer = csv.writer(pseudo_buffer)

        # Generator function: Tạo dòng dữ liệu từng chút một
        def rows_generator():
            # [QUAN TRỌNG] Thêm BOM (Byte Order Mark) để Excel mở không bị lỗi font Tiếng Việt
            yield '\ufeff' 
            
            # Header
            yield writer.writerow(['Mã GD', 'Ngày giờ', 'Người ủng hộ', 'Chiến dịch', 'Số tiền', 'Trạng thái', 'Cổng TT'])
            
            # Data: Dùng .iterator() để không load tất cả vào RAM
            for d in queryset.iterator(chunk_size=1000):
                yield writer.writerow([
                    d.order_id,
                    localtime(d.created_at).strftime('%d/%m/%Y %H:%M'), # Format ngày giờ VN
                    d.donor_name,
                    d.campaign.title,
                    d.amount,
                    d.get_status_display(),
                    d.get_payment_method_display() # Lấy tên hiển thị đẹp (VD: VietQR thay vì vietqr)
                ])

        response = StreamingHttpResponse(rows_generator(), content_type="text/csv; charset=utf-8")
        response['Content-Disposition'] = 'attachment; filename="donations_export.csv"'
        return response


# ==============================================================================
# 4. QUẢN LÝ KIẾN THỨC (KNOWLEDGE CRUD)
# ==============================================================================

# --- CATEGORY ---
class CategoryListView(AdminRequiredMixin, ListView):
    model = KnowledgeCategory
    template_name = 'manager/knowledge/category_list.html'
    context_object_name = 'categories'
    paginate_by = 20

    def get_queryset(self):
        # Annotate đếm số bài viết trong mỗi danh mục
        qs = KnowledgeCategory.objects.annotate(
            article_count=Count('articles')
        ).order_by('order', 'name')

        # --- Logic Tìm kiếm ---
        keyword = self.request.GET.get('q')
        if keyword:
            qs = qs.filter(name__icontains=keyword)
        
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # --- Logic Thống kê (KPI Cards) ---
        # Tính toán trên toàn bộ DB (không tính phân trang)
        all_categories = KnowledgeCategory.objects.annotate(cnt=Count('articles'))
        
        total_articles = sum(c.cnt for c in all_categories)
        top_category = all_categories.order_by('-cnt').first()

        context['stats'] = {
            'total_categories': all_categories.count(),
            'total_articles': total_articles,
            'top_category_name': top_category.name if top_category else "Chưa có",
            'top_category_count': top_category.cnt if top_category else 0
        }
        return context

class CategoryCreateView(AdminRequiredMixin, SuccessMessageMixin, CreateView):
    model = KnowledgeCategory
    form_class = CategoryForm
    template_name = 'manager/form_base.html'
    success_url = reverse_lazy('manager:category_list')
    success_message = "Đã tạo danh mục '%(name)s' thành công."
    extra_context = {'title': 'Thêm Danh mục Mới'}

class CategoryUpdateView(AdminRequiredMixin, SuccessMessageMixin, UpdateView):
    model = KnowledgeCategory
    form_class = CategoryForm
    template_name = 'manager/form_base.html'
    success_url = reverse_lazy('manager:category_list')
    success_message = "Đã cập nhật danh mục '%(name)s'."
    extra_context = {'title': 'Chỉnh sửa Danh mục'}

class CategoryDeleteView(BaseDeleteView):
    model = KnowledgeCategory
    success_url = reverse_lazy('manager:category_list')

# --- ARTICLE ---
class ArticleListView(AdminRequiredMixin, ListView):
    model = KnowledgeArticle
    template_name = 'manager/knowledge/article_list.html'
    context_object_name = 'articles'
    paginate_by = 15

    def get_queryset(self):
        # 1. Eager load author và category để tối ưu query
        qs = KnowledgeArticle.objects.select_related('author', 'category').order_by('-is_featured', '-created_at')

        # 2. Lọc theo trạng thái & danh mục
        self.status = self.request.GET.get('status')
        self.category_id = self.request.GET.get('category')
        
        if self.status:
            qs = qs.filter(status=self.status)
        if self.category_id:
            qs = qs.filter(category_id=self.category_id)

        # 3. Tìm kiếm từ khóa (Tiêu đề, Tags, Tóm tắt)
        self.q = self.request.GET.get('q', '').strip()
        if self.q:
            qs = qs.filter(
                Q(title__icontains=self.q) | 
                Q(tags__icontains=self.q) |
                Q(summary__icontains=self.q)
            )

        return qs
    
    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        
        # --- Danh sách danh mục để đổ vào Dropdown Filter ---
        ctx['categories'] = KnowledgeCategory.objects.all()
        
        # --- Thống kê nhanh (Mini Dashboard) ---
        # Aggregate 1 lần để lấy số liệu tổng quan
        stats = KnowledgeArticle.objects.aggregate(
            total=Count('id'),
            published=Count('id', filter=Q(status='published')),
            draft=Count('id', filter=Q(status='draft')),
            featured=Count('id', filter=Q(is_featured=True))
        )
        ctx['stats'] = stats

        # --- Giữ params cho phân trang ---
        ctx['current_status'] = self.status
        ctx['current_cat'] = self.category_id
        ctx['search_query'] = self.q
        
        return ctx

class ArticleCreateView(AdminRequiredMixin, SuccessMessageMixin, CreateView):
    model = KnowledgeArticle
    form_class = ArticleForm
    template_name = 'manager/form_base.html' # Dùng chung form base cho gọn
    success_url = reverse_lazy('manager:article_list')
    success_message = "Đã xuất bản bài viết mới: %(title)s"
    extra_context = {'title': 'Viết bài chuyên gia'}

    def form_valid(self, form):
        # Tự động gán tác giả là người đang login (Admin/Staff)
        form.instance.author = self.request.user
        return super().form_valid(form)

class ArticleUpdateView(AdminRequiredMixin, SuccessMessageMixin, UpdateView):
    model = KnowledgeArticle
    form_class = ArticleForm
    template_name = 'manager/form_base.html'
    success_url = reverse_lazy('manager:article_list')
    success_message = "Cập nhật bài viết thành công."
    extra_context = {'title': 'Chỉnh sửa bài viết'}

class ArticleDeleteView(BaseDeleteView):
    model = KnowledgeArticle
    success_url = reverse_lazy('manager:article_list')

# --- ACTIONS NHANH (TOGGLE) ---

@login_required
@user_passes_test(is_staff_check)
@require_POST # Bắt buộc dùng POST để bảo mật (tránh CSRF)
def toggle_article_status(request, pk):
    """Bật/Tắt trạng thái Xuất bản/Nháp"""
    article = get_object_or_404(KnowledgeArticle, pk=pk)
    
    if article.status == 'draft':
        article.status = 'published'
        msg = f"Đã xuất bản bài viết: {article.title}"
        tag = messages.SUCCESS
    else:
        article.status = 'draft'
        msg = f"Đã chuyển về nháp: {article.title}"
        tag = messages.WARNING
        
    article.save()
    messages.add_message(request, tag, msg)
    return redirect('manager:article_list')

@login_required
@user_passes_test(is_staff_check)
@require_POST
def toggle_article_featured(request, pk):
    """Bật/Tắt bài viết nổi bật (Featured)"""
    article = get_object_or_404(KnowledgeArticle, pk=pk)
    # Đảo ngược giá trị boolean
    article.is_featured = not article.is_featured
    article.save()
    
    status_msg = "đã được ghim lên Nổi bật" if article.is_featured else "đã bỏ ghim Nổi bật"
    messages.success(request, f"Bài viết '{article.title}' {status_msg}.")
    
    return redirect('manager:article_list')

# --- VIDEO ---
class VideoListView(AdminRequiredMixin, ListView):
    model = KnowledgeVideo
    template_name = 'manager/knowledge/video_list.html'
    context_object_name = 'videos'
    paginate_by = 12 # Hiển thị dạng lưới (Grid) nên để số chia hết cho 3 hoặc 4

    def get_queryset(self):
        # 1. Eager load
        qs = KnowledgeVideo.objects.select_related('category', 'author').order_by('-created_at')

        # 2. Lọc theo Danh mục
        self.category_id = self.request.GET.get('category')
        if self.category_id:
            qs = qs.filter(category_id=self.category_id)

        # 3. Tìm kiếm (Tiêu đề, Diễn giả)
        self.q = self.request.GET.get('q', '').strip()
        if self.q:
            qs = qs.filter(
                Q(title__icontains=self.q) | 
                Q(speaker__icontains=self.q)
            )
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        
        # --- Stats ---
        stats = KnowledgeVideo.objects.aggregate(
            total_videos=Count('id'),
            total_views=Sum('views')
        )
        ctx['stats'] = stats
        
        # --- Filter Data ---
        ctx['categories'] = KnowledgeCategory.objects.all()
        
        # --- Params ---
        ctx['current_cat'] = self.category_id
        ctx['search_query'] = self.q
        
        return ctx

class VideoCreateView(AdminRequiredMixin, SuccessMessageMixin, CreateView):
    model = KnowledgeVideo
    form_class = VideoForm
    template_name = 'manager/form_base.html'
    success_url = reverse_lazy('manager:video_list')
    success_message = "Đã thêm video mới thành công."
    extra_context = {'title': 'Thêm Video Hướng Dẫn'}

    def form_valid(self, form):
        # [QUAN TRỌNG] Tự động gán người đăng là Admin đang login
        form.instance.author = self.request.user
        return super().form_valid(form)

class VideoUpdateView(AdminRequiredMixin, SuccessMessageMixin, UpdateView):
    model = KnowledgeVideo
    form_class = VideoForm
    template_name = 'manager/form_base.html'
    success_url = reverse_lazy('manager:video_list')
    success_message = "Cập nhật thông tin video thành công."
    extra_context = {'title': 'Chỉnh sửa Video'}

class VideoDeleteView(BaseDeleteView):
    model = KnowledgeVideo
    success_url = reverse_lazy('manager:video_list')


# ==============================================================================
# 5. QUẢN LÝ USER & HÀNH TRÌNH
# ==============================================================================

# --- USER LIST & CRUD ---
class UserListView(AdminRequiredMixin, ListView):
    model = UserProfile
    template_name = 'manager/users/user_list.html'
    context_object_name = 'profiles'
    paginate_by = 20
    
    def get_queryset(self):
        # Select related 'user' để tránh N+1 query
        qs = UserProfile.objects.select_related('user').order_by('-user__date_joined')
        
        # 1. Lọc theo Vai trò (Role)
        self.role = self.request.GET.get('role')
        if self.role:
            qs = qs.filter(user_type=self.role)

        # 2. Lọc theo Trạng thái xác thực (Dùng cho Chuyên gia)
        self.status = self.request.GET.get('status')
        if self.status:
            qs = qs.filter(verification_status=self.status)

        # 3. Tìm kiếm (Username, Email, SĐT, Tên thật)
        self.q = self.request.GET.get('q', '').strip()
        if self.q:
            qs = qs.filter(
                Q(user__username__icontains=self.q) | 
                Q(user__email__icontains=self.q) | 
                Q(phone_number__icontains=self.q) |
                Q(user__first_name__icontains=self.q) |
                Q(user__last_name__icontains=self.q)
            )
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        
        # --- Thống kê KPI (Mini Dashboard) ---
        stats = UserProfile.objects.aggregate(
            total=Count('id'),
            experts_pending=Count('id', filter=Q(user_type='expert', verification_status='pending')),
            families=Count('id', filter=Q(user_type='family')),
            donors=Count('id', filter=Q(user_type='donor')),
        )
        ctx['stats'] = stats
        
        # Giữ lại params cho phân trang
        ctx['current_role'] = self.role
        ctx['current_status'] = self.status
        ctx['search_query'] = self.q
        return ctx

class UserUpdateView(AdminRequiredMixin, SuccessMessageMixin, UpdateView):
    """Admin cập nhật vai trò/trạng thái user"""
    model = UserProfile
    form_class = UserRoleForm
    template_name = 'manager/form_base.html'
    success_url = reverse_lazy('manager:user_list')
    success_message = "Cập nhật thông tin người dùng thành công."
    extra_context = {'title': 'Cập nhật Người dùng'}

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # Truyền thêm profile để hiển thị thông tin readonly (nếu cần)
        ctx['profile'] = self.object 
        return ctx

class UserDeleteView(BaseDeleteView):
    model = UserProfile
    success_url = reverse_lazy('manager:user_list')

# --- ACTIONS ---

@login_required
@user_passes_test(is_staff_check)
@require_POST # Bảo mật: Chỉ nhận POST
def verify_expert_action(request, pk, action):
    """Duyệt hoặc Từ chối hồ sơ chuyên gia"""
    profile = get_object_or_404(UserProfile, pk=pk)
    
    # Chỉ xử lý nếu là chuyên gia
    if profile.user_type != 'expert':
        messages.error(request, "Tài khoản này không phải là chuyên gia.")
        return redirect('manager:user_list')

    if action == 'approve':
        profile.verification_status = 'verified'
        profile.save()
        messages.success(request, f"✅ Đã duyệt hồ sơ chuyên gia: {profile.user.username}")
        
        # Gửi thông báo
        Notification.objects.create(
            sender=request.user, 
            recipient=profile.user, 
            title="Hồ sơ được duyệt", 
            message="Chúc mừng! Tài khoản chuyên gia của bạn đã được xác thực.", 
            notification_type='system'
        )
        
    elif action == 'reject':
        profile.verification_status = 'rejected'
        profile.save()
        messages.warning(request, f"⛔ Đã từ chối hồ sơ chuyên gia: {profile.user.username}")
        
        Notification.objects.create(
            sender=request.user, 
            recipient=profile.user, 
            title="Hồ sơ bị từ chối", 
            message="Hồ sơ chuyên gia chưa đạt yêu cầu. Vui lòng cập nhật lại thông tin.", 
            notification_type='system'
        )
        
    return redirect('manager:user_list')

# --- PATIENT PROFILES ---
class PatientProfileManagerView(AdminRequiredMixin, ListView):
    model = PatientProfile
    template_name = 'manager/journeys/profile_list.html'
    context_object_name = 'profiles'
    paginate_by = 15
    
    def get_queryset(self):
        # 1. Eager load để tối ưu
        qs = PatientProfile.objects.select_related('family_user').annotate(
            journal_count=Count('journal_entries')
        ).order_by('-created_at')

        # 2. Lọc theo trạng thái xác thực (Tab)
        self.status = self.request.GET.get('status')
        if self.status == 'pending':
            qs = qs.filter(is_verified_by_admin=False)
        elif self.status == 'verified':
            qs = qs.filter(is_verified_by_admin=True)

        # 3. Lọc theo Tình trạng điều trị (Dropdown)
        self.treatment = self.request.GET.get('treatment')
        if self.treatment:
            qs = qs.filter(treatment_status=self.treatment)

        # 4. Tìm kiếm (Tên bé, Tên phụ huynh, Bệnh lý)
        self.q = self.request.GET.get('q', '').strip()
        if self.q:
            qs = qs.filter(
                Q(nickname__icontains=self.q) | 
                Q(family_user__username__icontains=self.q) |
                Q(family_user__email__icontains=self.q) |
                Q(condition_category__icontains=self.q)
            )
        return qs
    
    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        
        # --- Stats cho Dashboard ---
        stats = PatientProfile.objects.aggregate(
            total=Count('id'),
            pending=Count('id', filter=Q(is_verified_by_admin=False)),
            featured=Count('id', filter=Q(is_featured=True)),
            success_treatment=Count('id', filter=Q(treatment_status='success'))
        )
        ctx['stats'] = stats
        
        # --- Danh sách lựa chọn cho Filter ---
        ctx['treatment_choices'] = PatientProfile.TREATMENT_STATUS_CHOICES
        
        # --- Giữ params phân trang ---
        ctx['current_status'] = self.status
        ctx['current_treatment'] = self.treatment
        ctx['search_query'] = self.q
        
        return ctx

class PatientProfileDeleteView(BaseDeleteView):
    model = PatientProfile
    success_url = reverse_lazy('manager:journey_profile_list')

# --- ACTIONS ---

@login_required
@user_passes_test(is_staff_check)
@require_POST
def approve_reject_profile(request, pk, action):
    """
    Duyệt hoặc Từ chối hồ sơ bệnh nhi.
    URL: /journeys/profiles/<pk>/action/<action>/
    """
    profile = get_object_or_404(PatientProfile, pk=pk)
    
    if action == 'approve':
        profile.is_verified_by_admin = True
        profile.save()
        messages.success(request, f"✅ Đã duyệt hồ sơ: {profile.nickname}")
        
        # Thông báo cho gia đình
        Notification.objects.create(
            sender=request.user, 
            recipient=profile.family_user, 
            title="Hồ sơ được duyệt", 
            message=f"Chúc mừng! Hồ sơ hành trình của bé {profile.nickname} đã được xác thực.", 
            notification_type='system'
        )
        
    elif action == 'reject':
        # Logic: Không xóa cứng, chỉ đánh dấu hoặc gửi thông báo để họ sửa
        # Ở đây theo yêu cầu của bạn là xóa (hoặc có thể thêm status 'rejected' vào model nếu muốn soft-delete)
        name = profile.nickname
        user = profile.family_user
        
        # Xóa hồ sơ (Cẩn thận: Xóa hồ sơ sẽ xóa luôn User nếu dùng OneToOne Cascade,
        # nhưng ở model bạn dùng on_delete=CASCADE ở field family_user thì xóa User mới mất Profile.
        # Ngược lại xóa Profile thì User vẫn còn (tùy thiết kế database).
        # Tạm thời ta xóa profile.
        profile.delete()
        
        messages.warning(request, f"⛔ Đã từ chối và xóa hồ sơ: {name}")
        
        Notification.objects.create(
            sender=request.user, 
            recipient=user, 
            title="Hồ sơ chưa đạt", 
            message=f"Hồ sơ hành trình của bé {name} chưa đạt yêu cầu. Vui lòng kiểm tra lại thông tin và tạo mới.", 
            notification_type='system'
        )
    
    return redirect('manager:journey_profile_list')

@login_required
@user_passes_test(is_staff_check)
@require_POST
def toggle_featured_profile(request, pk):
    """Bật/Tắt trạng thái Nổi bật (Featured)"""
    profile = get_object_or_404(PatientProfile, pk=pk)
    profile.is_featured = not profile.is_featured
    profile.save()
    
    status = "đã được ghim Nổi bật" if profile.is_featured else "đã bỏ ghim Nổi bật"
    messages.success(request, f"Hồ sơ bé {profile.nickname} {status}.")
    
    return redirect('manager:journey_profile_list')

# --- JOURNAL ---
class JournalEntryManagerView(AdminRequiredMixin, ListView):
    model = JournalEntry
    template_name = 'manager/journeys/journal_list.html'
    context_object_name = 'entries'
    paginate_by = 20
    
    def get_queryset(self):
        # 1. Eager load: Profile (để lấy tên bé), Family User (để lấy người đăng)
        # Annotate: Đếm like
        qs = JournalEntry.objects.select_related(
            'profile', 
            'profile__family_user'
        ).annotate(
            like_count=Count('likes')
        ).order_by('-created_at')

        # 2. Lọc theo Hồ sơ cụ thể (khi click từ trang Profile Detail)
        self.profile_id = self.request.GET.get('profile_id')
        if self.profile_id:
            qs = qs.filter(profile_id=self.profile_id)

        # 3. Lọc theo Mốc quan trọng
        self.milestone = self.request.GET.get('milestone')
        if self.milestone == 'true':
            qs = qs.filter(is_milestone=True)

        # 4. Tìm kiếm nội dung/tiêu đề
        self.q = self.request.GET.get('q', '').strip()
        if self.q:
            qs = qs.filter(
                Q(title__icontains=self.q) | 
                Q(content__icontains=self.q) |
                Q(profile__nickname__icontains=self.q)
            )
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        
        # --- Stats ---
        # Tính toán trên toàn bộ DB (hoặc filtered QS nếu muốn)
        total_photos = JournalEntry.objects.exclude(photo='').count()
        ctx['stats'] = {
            'total_entries': JournalEntry.objects.count(),
            'total_photos': total_photos,
            'milestones': JournalEntry.objects.filter(is_milestone=True).count(),
            'today_count': JournalEntry.objects.filter(created_at__date=timezone.now().date()).count()
        }

        # Nếu đang lọc theo profile, lấy thông tin profile đó để hiển thị breadcrumb
        if self.profile_id:
            from apps.journeys.models import PatientProfile
            ctx['current_profile'] = get_object_or_404(PatientProfile, pk=self.profile_id)

        # Params giữ lại khi phân trang
        ctx['search_query'] = self.q
        ctx['current_profile_id'] = self.profile_id
        ctx['is_milestone'] = self.milestone
        
        return ctx

# --- ACTIONS ---

@login_required
@user_passes_test(is_staff_check)
@require_POST
def delete_journal_entry(request, pk):
    """Xóa nhật ký vi phạm"""
    entry = get_object_or_404(JournalEntry, pk=pk)
    profile_name = entry.profile.nickname
    entry.delete()
    
    messages.warning(request, f"Đã xóa vĩnh viễn bài nhật ký của bé {profile_name}.")
    
    # Redirect về trang trước đó (giữ bộ lọc)
    return redirect(request.META.get('HTTP_REFERER', 'manager:journey_journal_list'))

@login_required
@user_passes_test(is_staff_check)
@require_POST
def toggle_journal_milestone(request, pk):
    """Admin đánh dấu bài viết là mốc quan trọng (nếu gia đình quên)"""
    entry = get_object_or_404(JournalEntry, pk=pk)
    entry.is_milestone = not entry.is_milestone
    entry.save()
    
    status = "đã được đánh dấu là Mốc quan trọng" if entry.is_milestone else "đã bỏ đánh dấu Mốc quan trọng"
    messages.success(request, f"Bài viết '{entry.title}' {status}.")
    
    return redirect(request.META.get('HTTP_REFERER', 'manager:journey_journal_list'))


# ==============================================================================
# 6. QUẢN LÝ THÔNG BÁO (NOTIFICATIONS)
# ==============================================================================

class NotificationManagerView(AdminRequiredMixin, ListView):
    model = Notification
    template_name = 'manager/notifications/notification_list.html'
    context_object_name = 'notifications'
    paginate_by = 20
    
    def get_queryset(self):
        # 1. Eager load
        qs = Notification.objects.select_related('sender', 'recipient').order_by('-created_at')

        # 2. Lọc theo Trạng thái (Đã đọc/Chưa đọc)
        self.status = self.request.GET.get('status')
        if self.status == 'unread':
            qs = qs.filter(is_read=False)
        elif self.status == 'read':
            qs = qs.filter(is_read=True)

        # 3. Lọc theo Loại (Type)
        self.n_type = self.request.GET.get('type')
        if self.n_type:
            qs = qs.filter(notification_type=self.n_type)

        # 4. Tìm kiếm (Người nhận, Tiêu đề)
        self.q = self.request.GET.get('q', '').strip()
        if self.q:
            qs = qs.filter(
                Q(title__icontains=self.q) | 
                Q(message__icontains=self.q) |
                Q(recipient__username__icontains=self.q) |
                Q(recipient__email__icontains=self.q)
            )
        return qs
    
    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        
        # --- Stats ---
        stats = Notification.objects.aggregate(
            total=Count('id'),
            unread=Count('id', filter=Q(is_read=False)),
            system=Count('id', filter=Q(notification_type='system')),
        )
        ctx['stats'] = stats
        
        # Lấy danh sách choices để đổ vào filter dropdown
        ctx['type_choices'] = Notification.TYPES
        
        # Params giữ lại khi phân trang
        ctx['current_status'] = self.status
        ctx['current_type'] = self.n_type
        ctx['search_query'] = self.q
        
        return ctx

# --- ACTIONS ---

@login_required
@user_passes_test(is_staff_check)
@require_POST
def notification_action(request, pk, action):
    """
    Xử lý hành động: Xóa hoặc Đánh dấu đã đọc
    URL: /notifications/<pk>/action/<action>/
    """
    note = get_object_or_404(Notification, pk=pk)
    
    if action == 'delete':
        note.delete()
        messages.success(request, "Đã xóa thông báo.")
    elif action == 'mark_read':
        note.is_read = True
        note.save()
        messages.info(request, "Đã đánh dấu là Đã xem.")
    
    return redirect(request.META.get('HTTP_REFERER', 'manager:notification_list'))

@login_required
@user_passes_test(is_staff_check)
@require_POST
def notification_mark_all_read(request):
    """Đánh dấu TẤT CẢ thông báo là đã đọc (Clean up)"""
    # Chỉ đánh dấu những cái hiển thị trong list hiện tại (hoặc toàn bộ DB tùy nhu cầu)
    # Ở đây ta xử lý toàn bộ DB để dọn dẹp
    count = Notification.objects.filter(is_read=False).update(is_read=True)
    messages.success(request, f"Đã đánh dấu {count} thông báo là Đã đọc.")
    return redirect('manager:notification_list')
    

donation_history_view = DonationListView.as_view()