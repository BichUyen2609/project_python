# apps/community/admin.py
from django.contrib import admin
# Giả sử các model này nằm trong app community
from .models import ForumTopic, ForumPost, PostComment, CommunityEvent

@admin.register(ForumTopic)
class ForumTopicAdmin(admin.ModelAdmin):
    list_display = ('name', 'description')

@admin.register(ForumPost)
class ForumPostAdmin(admin.ModelAdmin):
    list_display = ('title', 'topic', 'author', 'created_at')
    list_filter = ('topic', 'author')
    search_fields = ('title', 'content')

# Đăng ký các model còn lại một cách đơn giản
admin.site.register(PostComment)
admin.site.register(CommunityEvent)