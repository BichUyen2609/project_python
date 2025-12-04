# apps/knowledge/admin.py
from django.contrib import admin
from django.utils.html import format_html
from .models import KnowledgeCategory, KnowledgeArticle, KnowledgeVideo, QuickLink

# --- 1. DANH MỤC ---
@admin.register(KnowledgeCategory)
class KnowledgeCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'color_display', 'order', 'article_count')
    prepopulated_fields = {'slug': ('name',)} # Tự động tạo slug
    search_fields = ('name',)
    list_editable = ('order',) # Cho phép sửa thứ tự nhanh

    def color_display(self, obj):
        return format_html(
            '<span style="background-color: {}; width: 30px; height: 20px; display: inline-block; border: 1px solid #ccc;"></span> {}',
            obj.color, obj.color
        )
    color_display.short_description = "Màu sắc"

    def article_count(self, obj):
        return obj.articles.count()
    article_count.short_description = "Số bài viết"


# --- 2. BÀI VIẾT ---
@admin.register(KnowledgeArticle)
class KnowledgeArticleAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'category', 'status_label', 'is_featured', 'views', 'created_at')
    list_filter = ('status', 'is_featured', 'category', 'created_at')
    search_fields = ('title', 'content', 'author__username', 'tags')
    prepopulated_fields = {'slug': ('title',)}
    readonly_fields = ('views', 'created_at', 'updated_at')
    
    # Hành động hàng loạt
    actions = ['make_published', 'make_draft']

    def status_label(self, obj):
        color = 'green' if obj.status == 'published' else 'gray'
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            color, obj.get_status_display()
        )
    status_label.short_description = "Trạng thái"

    def make_published(self, request, queryset):
        queryset.update(status='published')
    make_published.short_description = "Xuất bản các bài viết đã chọn"

    def make_draft(self, request, queryset):
        queryset.update(status='draft')
    make_draft.short_description = "Chuyển về nháp"

    def save_model(self, request, obj, form, change):
        if not obj.pk: # Chỉ gán tác giả khi tạo mới nếu chưa có
            obj.author = request.user
        super().save_model(request, obj, form, change)


# --- 3. VIDEO ---
@admin.register(KnowledgeVideo)
class KnowledgeVideoAdmin(admin.ModelAdmin):
    list_display = ('title', 'speaker', 'category', 'duration', 'views', 'created_at')
    list_filter = ('category', 'created_at')
    search_fields = ('title', 'speaker')
    prepopulated_fields = {'slug': ('title',)}


# --- 4. LIÊN KẾT NHANH ---
@admin.register(QuickLink)
class QuickLinkAdmin(admin.ModelAdmin):
    list_display = ('title', 'url', 'order', 'is_active')
    list_editable = ('order', 'is_active') # Sửa nhanh true/false và thứ tự