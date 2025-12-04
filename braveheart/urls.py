# braveheart/urls.py
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

# Import view trang chủ từ app core
from apps.core.views import home_view 

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('apps.core.urls')), # URL cho app core
    path('users/', include('apps.users.urls')), # URL cho app users
    path('journeys/', include('apps.journeys.urls')), # URL cho app journeys
    path('fundraising/', include('apps.fundraising.urls')), # Tương tự cho các app khác
    path('community/', include('apps.community.urls')), # URL cho app community
    path('knowledge/', include('apps.knowledge.urls')), # URL cho app knowledge
    path('notifications/', include('apps.notifications.urls')), # URL cho app notifications
    path('quan-ly/', include('apps.manager.urls')),
]


# Cấu hình để Django phục vụ file media (ảnh upload) trong môi trường development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)