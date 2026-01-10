from django.urls import path
from . import views

app_name = 'orders'

urlpatterns = [
    path('', views.order_list, name='list'),
    path('<int:pk>/', views.order_detail, name='detail'),
    path('api/list/', views.order_list_api, name='api_list'),
    path('api/detail/<str:order_no>/', views.order_detail_api, name='api_detail'),
    path('api/confirm/<str:order_no>/', views.confirm_order_api, name='api_confirm_order'),
    path('api/modify-status/<str:order_no>/<int:action>/', views.modify_status_api, name='api_modify_status'),
    path('api/debug/<str:order_no>/', views.debug_order_api, name='api_debug'),
]
