# apps/fundraising/admin.py
from django.contrib import admin
# Giả sử các model này nằm trong app fundraising
from .models import FundraisingCampaign, Donation, CampaignPostVerification

class DonationInline(admin.TabularInline):
    model = Donation
    extra = 0
    fields = ('donor_name', 'amount', 'message', 'created_at', 'is_anonymous')
    readonly_fields = fields # Cải tiến: làm cho tất cả các trường chỉ đọc
    classes = ['collapse']

class CampaignPostVerificationInline(admin.TabularInline):
    model = CampaignPostVerification
    extra = 1
    classes = ['collapse']

@admin.register(FundraisingCampaign)
class FundraisingCampaignAdmin(admin.ModelAdmin):
    list_display = ('title', 'profile', 'goal_amount', 'current_amount', 'status', 'end_date')
    list_filter = ('status',)
    search_fields = ('title', 'profile__nickname')
    list_editable = ('status',)
    inlines = [DonationInline, CampaignPostVerificationInline]
    list_per_page = 20

@admin.register(Donation)
class DonationAdmin(admin.ModelAdmin):
    list_display = ('donor_name', 'amount', 'campaign', 'created_at', 'is_anonymous')
    list_filter = ('campaign__title', 'is_anonymous')
    search_fields = ('donor_name', 'campaign__title')
    readonly_fields = ('campaign', 'donor', 'donor_name', 'amount', 'message', 'is_anonymous', 'created_at')
    list_per_page = 30

@admin.register(CampaignPostVerification)
class CampaignPostVerificationAdmin(admin.ModelAdmin):
    list_display = ('title', 'campaign', 'uploaded_at')
    list_filter = ('campaign__title',)
    search_fields = ('title',)