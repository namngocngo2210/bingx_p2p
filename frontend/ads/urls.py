from django.urls import path
from . import views

app_name = 'ads'

urlpatterns = [
    path('', views.AdsListView.as_view(), name='list'),
    path('create/', views.AdsCreateView.as_view(), name='create'),
    path('<int:pk>/update-step/', views.AdsUpdateStepView.as_view(), name='update_step'),
]
