from django.urls import path
from . import views

app_name = 'ads'

urlpatterns = [
    path('', views.AdsListView.as_view(), name='list'),
    path('create/', views.AdsCreateView.as_view(), name='create'),
    path('<int:pk>/update-step/', views.AdsUpdateStepView.as_view(), name='update_step'),
    path('<int:pk>/update-trade-type/', views.AdsUpdateTradeTypeView.as_view(), name='update_trade_type'),
    path('<int:pk>/toggle-status/', views.AdsToggleStatusView.as_view(), name='toggle_status'),
    path('api/list/', views.api_list, name='api_list'),
    path('<int:pk>/delete/', views.AdsDeleteView.as_view(), name='delete'),
]
