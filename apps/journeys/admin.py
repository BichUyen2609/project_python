# apps/journeys/admin.py
from django.contrib import admin
from .models import PatientProfile, JournalEntry

class JournalEntryInline(admin.TabularInline):
    model = JournalEntry
    extra = 1
    fields = ('title', 'content', 'photo', 'created_at', 'is_milestone')
    readonly_fields = ('created_at',)
    classes = ['collapse'] # Cải tiến: Thu gọn mặc định cho gọn gàng

@admin.register(PatientProfile)
class PatientProfileAdmin(admin.ModelAdmin):
    list_display = ('nickname', 'family_user', 'condition_category', 'treatment_status', 'created_at', 'is_verified_by_admin', 'is_featured')
    list_filter = ('is_verified_by_admin', 'is_featured', 'condition_category', 'location', 'treatment_status')
    search_fields = ('nickname', 'family_user__username', 'story')
    list_editable = ('is_verified_by_admin', 'is_featured', 'treatment_status')
    readonly_fields = ('created_at',)
    actions = ['approve_profiles', 'feature_profiles']
    inlines = [JournalEntryInline]
    list_per_page = 20

    @admin.action(description="Duyệt các hồ sơ đã chọn")
    def approve_profiles(self, request, queryset):
        queryset.update(is_verified_by_admin=True)

    @admin.action(description="Đánh dấu nổi bật các hồ sơ đã chọn")
    def feature_profiles(self, request, queryset):
        queryset.update(is_featured=True)

@admin.register(JournalEntry)
class JournalEntryAdmin(admin.ModelAdmin):
    list_display = ('title', 'profile', 'created_at', 'is_milestone')
    list_filter = ('is_milestone', 'profile__nickname')
    search_fields = ('title', 'content')
    list_per_page = 25