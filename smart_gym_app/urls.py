from django.urls import path
from . import views

urlpatterns = [
    path("memberships/plans/", views.membership_plans, name="membership_plans"),
    path('', views.index),
    path('login/', views.auth_view, name='login'),
]