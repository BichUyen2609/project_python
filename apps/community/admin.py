from django.contrib import admin
from django.utils.html import format_html
from .models import (
    ForumTopic, ForumPost, PostComment, 
    CommunityGroup, GroupMember, 
    CommunityEvent, UserFollow
)

# --- 1. QUẢN LÝ CHỦ ĐỀ ---
@admin.register(ForumTopic)
class ForumTopicAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'post_count_display', 'color_display')
    prepopulated_fields = {'slug': ('name',)} 
    search_fields = ('name',)

    def post_count_display(self, obj):
        return obj.posts.filter(status='published').count()
    post_count_display.short_description = "Số bài viết"

    def color_display(self, obj):
        return format_html(
            '<span style="background-color: {}; width: 20px; height: 20px; display: inline-block; border-radius: 50%; border: 1px solid #ccc;"></span> {}',
            obj.color, obj.color
        )
    color_display.short_description = "Màu sắc"


# --- 2. QUẢN LÝ NHÓM & THÀNH VIÊN ---

class GroupMemberInline(admin.TabularInline):
    """
    Cho phép quản lý thành viên (Duyệt/Chặn) ngay trong trang chi tiết Nhóm
    """
    model = GroupMember
    extra = 1
    raw_id_fields = ('user',) 
    fields = ('user', 'role', 'status', 'joined_at')
    readonly_fields = ('joined_at',) # Ngày tham gia không sửa được

@admin.register(CommunityGroup)
class CommunityGroupAdmin(admin.ModelAdmin):
    list_display = ('name', 'privacy_label', 'audience_label', 'is_official', 'created_by', 'total_members')
    list_filter = ('privacy', 'is_official', 'target_audience', 'created_at')
    search_fields = ('name', 'description')
    prepopulated_fields = {'slug': ('name',)}
    inlines = [GroupMemberInline] 

    def total_members(self, obj):
        return obj.member_count # Sử dụng property đã định nghĩa trong model
    total_members.short_description = "Thành viên (Đã duyệt)"

    def privacy_label(self, obj):
        icon = '🔓' if obj.privacy == 'public' else '🔒'
        color = 'green' if obj.privacy == 'public' else 'red'
        return format_html('<span style="color: {};">{} {}</span>', color, icon, obj.get_privacy_display())
    privacy_label.short_description = "Quyền riêng tư"

    def audience_label(self, obj):
        return obj.get_target_audience_display()
    audience_label.short_description = "Đối tượng"


# --- 3. QUẢN LÝ BÀI VIẾT ---
@admin.register(ForumPost)
class ForumPostAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'status_label', 'location_display', 'created_at', 'is_pinned', 'views')
    list_filter = ('status', 'is_pinned', 'created_at', 'topic', 'group')
    search_fields = ('title', 'content', 'author__username')
    prepopulated_fields = {'slug': ('title',)}
    
    actions = ['approve_posts', 'reject_posts', 'mark_as_pinned']

    def location_display(self, obj):
        if obj.group:
            return format_html('<b>[Nhóm]</b> {}', obj.group.name)
        if obj.topic:
            return format_html('<i>[Chủ đề]</i> {}', obj.topic.name)
        return "-"
    location_display.short_description = "Khu vực đăng"

    def status_label(self, obj):
        colors = {
            'draft': 'gray',
            'pending': 'orange',
            'published': 'green',
            'rejected': 'red',
        }
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            colors.get(obj.status, 'black'),
            obj.get_status_display()
        )
    status_label.short_description = "Trạng thái"

    def approve_posts(self, request, queryset):
        updated = queryset.update(status='published')
        self.message_user(request, f"Đã duyệt xuất bản {updated} bài viết.")
    approve_posts.short_description = "Duyệt bài viết (Publish)"

    def reject_posts(self, request, queryset):
        updated = queryset.update(status='rejected')
        self.message_user(request, f"Đã từ chối {updated} bài viết.")
    reject_posts.short_description = "Từ chối bài viết"
    
    def mark_as_pinned(self, request, queryset):
        queryset.update(is_pinned=True)
    mark_as_pinned.short_description = "Ghim bài viết lên đầu"


# --- 4. QUẢN LÝ BÌNH LUẬN ---
@admin.register(PostComment)
class PostCommentAdmin(admin.ModelAdmin):
    list_display = ('author', 'content_snippet', 'post_link', 'created_at')
    search_fields = ('content', 'author__username')
    raw_id_fields = ('post', 'author', 'parent')

    def content_snippet(self, obj):
        return obj.content[:50] + "..." if len(obj.content) > 50 else obj.content
    content_snippet.short_description = "Nội dung"

    def post_link(self, obj):
        if obj.post:
            return obj.post.title
        return "-"
    post_link.short_description = "Bài viết"


# --- 5. QUẢN LÝ SỰ KIỆN ---
@admin.register(CommunityEvent)
class CommunityEventAdmin(admin.ModelAdmin):
    list_display = ('title', 'event_type', 'target_audience_display', 'start_time', 'speaker', 'attendees_count')
    list_filter = ('event_type', 'target_audience', 'start_time')
    search_fields = ('title', 'speaker', 'location')
    filter_horizontal = ('attendees',) 

    def attendees_count(self, obj):
        return obj.attendees.count()
    attendees_count.short_description = "Đăng ký"

    def target_audience_display(self, obj):
        return obj.get_target_audience_display()
    target_audience_display.short_description = "Dành cho"


# --- 6. QUẢN LÝ THEO DÕI ---
@admin.register(UserFollow)
class UserFollowAdmin(admin.ModelAdmin):
    list_display = ('follower', 'followed_user', 'created_at')
    search_fields = ('follower__username', 'followed_user__username')