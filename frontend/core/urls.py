"""
URL configuration for core project.
"""
from django.contrib import admin
from django.urls import path, include
from django.contrib.auth.decorators import login_required
from . import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('users/', include('users.urls')),
    path('accounts/', include('accounts.urls')),
    path('ads/', include('ads.urls')),
    path('orders/', include('orders.urls')),
    path('transactions/', include('transactions.urls')),
    path('', views.dashboard_view, name='dashboard'),
    path('api/dashboard/', views.dashboard_api, name='dashboard_api'),
]
