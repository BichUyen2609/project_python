# apps/knowledge/admin.py
from django.contrib import admin
# Giả sử các model này nằm trong app knowledge
from .models import KnowledgeArticle, KnowledgeVideo

@admin.register(KnowledgeArticle)
class KnowledgeArticleAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'category', 'updated_at')
    list_filter = ('category', 'author')
    search_fields = ('title', 'content')

    def save_model(self, request, obj, form, change):
        if not obj.pk: # Chỉ gán tác giả khi tạo mới
            obj.author = request.user
        super().save_model(request, obj, form, change)

admin.site.register(KnowledgeVideo)