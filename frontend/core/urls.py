"""
URL configuration for core project.
"""
from django.contrib import admin
from django.urls import path, include
from django.views.generic import TemplateView
from django.contrib.auth.decorators import login_required

urlpatterns = [
    path('admin/', admin.site.urls),
    path('users/', include('users.urls')),
    path('accounts/', include('accounts.urls')),
    path('ads/', include('ads.urls')),
    path('orders/', include('orders.urls')),
    path('transactions/', include('transactions.urls')),
    path('', login_required(TemplateView.as_view(template_name='dashboard.html')), name='dashboard'),
]
