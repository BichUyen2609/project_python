# apps/users/admin.py
from django.contrib import admin
from .models import UserProfile

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'get_user_type_display', 'phone_number', 'verification_status')
    list_filter = ('user_type', 'verification_status')
    search_fields = ('user__username', 'user__email', 'phone_number')
    list_per_page = 20
    
    # Cải tiến: Hiển thị tên đầy đủ của vai trò
    @admin.display(description='Vai trò', ordering='user_type')
    def get_user_type_display(self, obj):
        return obj.get_user_type_display()