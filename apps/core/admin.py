# apps/core/admin.py

# Import các module admin từ các app khác để Django có thể tìm thấy chúng
import apps.users.admin
import apps.journeys.admin
import apps.fundraising.admin
import apps.community.admin
import apps.knowledge.admin

# Bạn có thể để trống file này, hoặc đăng ký các model của app core (nếu có)
# from django.contrib import admin
# from .models import SomeCoreModel
# admin.site.register(SomeCoreModel)