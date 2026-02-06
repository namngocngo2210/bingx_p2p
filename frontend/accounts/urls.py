from django.urls import path
from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('', views.account_list, name='list'),
    path('create/', views.account_create, name='create'),
    path('<int:pk>/edit/', views.account_edit, name='edit'),
    path('<int:pk>/delete/', views.account_delete, name='delete'),
    # Config JSON API
    path('api/config/', views.get_config_api, name='get_config'),
    path('api/config/save/', views.save_config_api, name='save_config'),
    
]
