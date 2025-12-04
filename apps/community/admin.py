#apps/community/admin.py
from django.contrib import admin
from django.db.models import Count, Q
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from .models import (
    ForumTopic, ForumPost, PostComment, 
    CommunityGroup, GroupMember, 
    CommunityEvent, UserFollow
)

# ==============================================================================
# 1. QUẢN LÝ CHỦ ĐỀ (TOPIC)
# ==============================================================================
@admin.register(ForumTopic)
class ForumTopicAdmin(admin.ModelAdmin):
    list_display = ('name_display', 'slug', 'post_count', 'color_preview')
    search_fields = ('name',)
    prepopulated_fields = {'slug': ('name',)}
    
    def get_queryset(self, request):
        # Tối ưu: Đếm số bài viết trong 1 câu lệnh SQL
        qs = super().get_queryset(request)
        return qs.annotate(
            _post_count=Count('posts', filter=Q(posts__status='published'))
        )

    @admin.display(description='Chủ đề', ordering='name')
    def name_display(self, obj):
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            obj.color, obj.name
        )

    @admin.display(description='Số bài viết', ordering='_post_count')
    def post_count(self, obj):
        return obj._post_count

    @admin.display(description='Màu sắc')
    def color_preview(self, obj):
        return format_html(
            '<div style="background-color: {}; width: 24px; height: 24px; border-radius: 50%; border: 1px solid #ddd;"></div>',
            obj.color
        )


# ==============================================================================
# 2. QUẢN LÝ NHÓM & THÀNH VIÊN (GROUP)
# ==============================================================================
class GroupMemberInline(admin.TabularInline):
    model = GroupMember
    extra = 0
    autocomplete_fields = ['user'] # Tối ưu: Tìm kiếm user thay vì dropdown list
    fields = ('user', 'role', 'status', 'joined_at')
    readonly_fields = ('joined_at',)
    classes = ['collapse'] # Thu gọn mặc định cho đỡ rối

@admin.register(CommunityGroup)
class CommunityGroupAdmin(admin.ModelAdmin):
    list_display = ('name', 'status_badges', 'created_by', 'member_count_display', 'created_at')
    list_filter = ('is_official', 'privacy', 'target_audience')
    search_fields = ('name', 'description')
    prepopulated_fields = {'slug': ('name',)}
    autocomplete_fields = ['created_by'] # Tối ưu tìm kiếm người tạo
    inlines = [GroupMemberInline]
    date_hierarchy = 'created_at'

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.annotate(
            _member_count=Count('groupmember', filter=Q(groupmember__status='approved'))
        ).select_related('created_by')

    @admin.display(description='Thành viên', ordering='_member_count')
    def member_count_display(self, obj):
        return f"{obj._member_count} người"

    @admin.display(description='Trạng thái & Phân loại')
    def status_badges(self, obj):
        # Kết hợp nhiều badge vào 1 cột cho gọn
        privacy_icon = '🔓' if obj.privacy == 'public' else '🔒'
        privacy_color = '#28a745' if obj.privacy == 'public' else '#dc3545'
        
        html = f'<span style="color: {privacy_color}; margin-right: 10px;">{privacy_icon} {obj.get_privacy_display()}</span>'
        
        if obj.is_official:
            html += '<span style="background: #007bff; color: white; padding: 2px 6px; border-radius: 4px; font-size: 10px;">CHÍNH THỨC</span> '
        
        html += f'<span style="background: #eee; color: #333; padding: 2px 6px; border-radius: 4px; font-size: 10px;">{obj.get_target_audience_display()}</span>'
        return format_html(html)


# ==============================================================================
# 3. QUẢN LÝ BÀI VIẾT (POSTS)
# ==============================================================================
@admin.register(ForumPost)
class ForumPostAdmin(admin.ModelAdmin):
    list_display = ('title_snippet', 'author_info', 'context_badge', 'status_badge', 'stats_info', 'created_at')
    list_filter = ('status', 'is_pinned', 'created_at', 'topic')
    search_fields = ('title', 'content', 'author__username', 'author__email')
    prepopulated_fields = {'slug': ('title',)}
    autocomplete_fields = ['author', 'group', 'topic'] # Tối ưu dropdown
    date_hierarchy = 'created_at'
    actions = ['approve_posts', 'reject_posts', 'pin_posts', 'unpin_posts']
    list_select_related = ('author', 'group', 'topic') # Tối ưu SQL Query

    @admin.display(description='Tiêu đề')
    def title_snippet(self, obj):
        return obj.title[:50] + "..." if len(obj.title) > 50 else obj.title

    @admin.display(description='Tác giả')
    def author_info(self, obj):
        return f"{obj.author.username}"

    @admin.display(description='Nơi đăng')
    def context_badge(self, obj):
        if obj.group:
            return format_html('<span style="color: #6f42c1;">👥 {}</span>', obj.group.name)
        if obj.topic:
            return format_html('<span style="color: #00897b;">🏷️ {}</span>', obj.topic.name)
        return "-"

    @admin.display(description='Trạng thái')
    def status_badge(self, obj):
        colors = {
            'draft': '#6c757d',
            'pending': '#ffc107',
            'published': '#28a745',
            'rejected': '#dc3545',
        }
        color = colors.get(obj.status, 'black')
        icon = '📌 ' if obj.is_pinned else ''
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}{}<br><small>{}</small></span>',
            color, icon, obj.get_status_display().upper(), obj.status
        )

    @admin.display(description='Tương tác')
    def stats_info(self, obj):
        return format_html(
            '<span title="Lượt xem">👁️ {}</span> | <span title="Lượt thích">❤️ {}</span>',
            obj.views, obj.likes.count()
        )

    # --- Actions ---
    @admin.action(description="✅ Duyệt bài viết (Publish)")
    def approve_posts(self, request, queryset):
        queryset.update(status='published')

    @admin.action(description="⛔ Từ chối bài viết")
    def reject_posts(self, request, queryset):
        queryset.update(status='rejected')
        
    @admin.action(description="📌 Ghim bài viết")
    def pin_posts(self, request, queryset):
        queryset.update(is_pinned=True)

    @admin.action(description="📍 Bỏ ghim bài viết")
    def unpin_posts(self, request, queryset):
        queryset.update(is_pinned=False)


# ==============================================================================
# 4. QUẢN LÝ BÌNH LUẬN (COMMENTS)
# ==============================================================================
@admin.register(PostComment)
class PostCommentAdmin(admin.ModelAdmin):
    list_display = ('author', 'content_preview', 'post_link', 'created_at')
    search_fields = ('content', 'author__username', 'post__title')
    autocomplete_fields = ['author', 'post', 'parent']
    list_select_related = ('author', 'post')

    @admin.display(description='Nội dung')
    def content_preview(self, obj):
        return obj.content[:60] + "..." if len(obj.content) > 60 else obj.content

    @admin.display(description='Bài viết gốc')
    def post_link(self, obj):
        if obj.post:
            return format_html('<a href="/admin/community/forumpost/{}/change/">{}</a>', obj.post.id, obj.post.title)
        return "-"


# ==============================================================================
# 5. QUẢN LÝ SỰ KIỆN (EVENTS)
# ==============================================================================
@admin.register(CommunityEvent)
class CommunityEventAdmin(admin.ModelAdmin):
    list_display = ('title', 'event_type_badge', 'time_info', 'speaker', 'attendees_count')
    list_filter = ('event_type', 'target_audience', 'start_time')
    search_fields = ('title', 'speaker', 'location')
    autocomplete_fields = ['organizer']
    filter_horizontal = ('attendees',)
    date_hierarchy = 'start_time'

    @admin.display(description='Đăng ký')
    def attendees_count(self, obj):
        return obj.attendees.count()

    @admin.display(description='Loại hình & Đối tượng')
    def event_type_badge(self, obj):
        type_color = 'info' if obj.event_type == 'online' else 'warning'
        return format_html(
            '<span style="font-weight:bold;">[{}]</span> <br> <small>Dành cho: {}</small>',
            obj.get_event_type_display(),
            obj.get_target_audience_display()
        )
    
    @admin.display(description='Thời gian')
    def time_info(self, obj):
        return obj.start_time.strftime("%d/%m/%Y %H:%M")


# ==============================================================================
# 6. QUẢN LÝ THEO DÕI (FOLLOWS)
# ==============================================================================
@admin.register(UserFollow)
class UserFollowAdmin(admin.ModelAdmin):
    list_display = ('follower', 'followed_user', 'created_at')
    search_fields = ('follower__username', 'followed_user__username')
    autocomplete_fields = ['follower', 'followed_user']
    list_select_related = ('follower', 'followed_user')