"""
URL configuration for core project.
"""
from django.contrib import admin
from django.urls import path, include
from django.contrib.auth.decorators import login_required
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from . import views

# DRF Router
from accounts import payment_views
from accounts.api_views import PlatformViewSet, AccountViewSet, SystemConfigViewSet, ConfigJsonAPIView
from ads.api_views import AdvertisementViewSet
from orders.api_views import OrderViewSet, PendingReleaseViewSet

router = DefaultRouter()
router.register(r'platforms', PlatformViewSet, basename='platform')
router.register(r'accounts', AccountViewSet, basename='account')
router.register(r'system-config', SystemConfigViewSet, basename='system-config')
router.register(r'ads', AdvertisementViewSet, basename='ad')
router.register(r'orders', OrderViewSet, basename='order')
router.register(r'pending-releases', PendingReleaseViewSet, basename='pending-release')

urlpatterns = [
    # Admin
    path('admin/', admin.site.urls),
    
    # Legacy template-based views
    path('users/', include('users.urls')),
    path('accounts/', include('accounts.urls')),
    path('ads/', include('ads.urls')),
    path('orders/', include('orders.urls')),
    path('transactions/', include('transactions.urls')),
    path('', views.dashboard_view, name='dashboard'),
    path('api/dashboard/', views.DashboardAPIView.as_view(), name='dashboard_api'),

    
    # DRF API endpoints
    path('api/', include(router.urls)),
    path('api/config/', ConfigJsonAPIView.as_view(), name='api-config'),
    
    # JWT Authentication
    path('api/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    
    # Payment Methods APIs (Proxy)
    path('api/payment-methods/system/', payment_views.list_system_methods, name='api_payment_system'),
    path('api/payment-methods/user/', payment_views.list_user_methods, name='api_payment_user'),
    path('api/payment-methods/add/', payment_views.add_user_method, name='api_payment_add'),
]

