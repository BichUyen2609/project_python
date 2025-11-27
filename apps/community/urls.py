from django.urls import path
from . import views

app_name = 'community'

urlpatterns = [
    path('', views.community_dashboard, name='dashboard'),
    path('post/<int:pk>/', views.post_detail, name='post_detail'),
    path('create/', views.create_post, name='create_post'),
]