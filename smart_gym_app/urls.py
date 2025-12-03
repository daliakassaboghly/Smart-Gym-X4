from django.urls import path
from . import views

urlpatterns = [
    path('', views.index , name= 'home'),
    path('login/', views.auth_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path("memberships/plans/", views.membership_plans, name="membership_plans"),
]