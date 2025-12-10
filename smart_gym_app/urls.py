from django.urls import path
from . import views

urlpatterns = [
    path('', views.index , name= 'home'),
    path('login/', views.auth_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path("membership/plans/", views.membership_plans_view, name="membership_plans"),
    path("membership/confirm/<int:plan_id>/",views.membership_confirmation_get,name="membership_confirm_get"),
    path("membership/confirm/submit/",views.membership_confirmation_post,name="membership_confirm_post"),
    path("membership/<int:membership_id>/edit/",views.edit_membership_get,name="edit_membership_get"),
    path("membership/edit/submit/",views.edit_membership_post,name="edit_membership_post"),
    path("membership/cancel/",views.cancel_membership_post,name="cancel_membership_post"),

    path("classes/",views.classes_list_view,name="classes_list"),
    path('classes/trainer/<int:trainer_id>/', views.classes_list_view, name='trainer_classes'),
    path("classes/book/",views.class_booking_post,name="class_booking_post"),
    path("classes/book/cancel/", views.class_booking_cancel_post, name="class_booking_cancel_post"),

    path("trainer/classes/calendar/",views.trainer_classes_calendar_view,name="trainer_classes_calendar"),
    path("trainer/classes/create/",views.trainer_create_class_post,name="trainer_create_class_post"),
    path("trainer/classes/<int:gym_class_id>/attendance/", views.trainer_attendance_get, name="trainer_attendance_get"),
    path("trainer/classes/attendance/submit/", views.trainer_attendance_post, name="trainer_attendance_post"),
    path("trainer/classes/edit/<int:gym_class_id>/", views.trainer_edit_class_get, name="trainer_edit_class_get"),
    path("trainer/classes/edit/", views.trainer_edit_class_post, name="trainer_edit_class_post"),
    path("trainer/classes/cancel/", views.trainer_cancel_class_post, name="trainer_cancel_class_post"),
    path('trainers/', views.trainers_list_view, name='trainers_list'),
    path('rate-trainer/<int:trainer_id>/', views.rate_trainer, name='rate_trainer'),
    
    path('about/', views.about_page),
     path('profile/', views.profile_view, name='profile'),
    path('profile/edit/', views.profile_edit_view, name='profile_edit'),
    path('dashboard/', views.dashboard_view, name='dashboard'),
    path('contact/', views.contact_page, name='contact'),
    #path('dashboard/', views.dashboard_page),
    path("admin_dashboard/", views.admin_dashboard_view, name="admin_dashboard"),
    path('admin_coaches/save/', views.admin_coach_save_post, name='admin_coach_save'),
    path("admin_clients/save/", views.admin_client_save, name="admin_client_save"),

    path("admin_bookings/class/<int:gym_class_id>/cancel/",views.admin_cancel_class_post,name="admin_cancel_class"),
    path("admin_bookings/booking/<int:booking_id>/cancel/",views.admin_cancel_booking_post,name="admin_cancel_booking"),

    path("admin_membership-plan/save/",views.admin_membership_plan_save,name="admin_membership_plan_save"),

]
