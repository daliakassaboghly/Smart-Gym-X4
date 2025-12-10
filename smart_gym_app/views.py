import json
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render, redirect
from django.contrib import messages
from datetime import datetime, timedelta, date, time
from django.utils import timezone
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.core.mail import send_mail, BadHeaderError
from .forms import CoachProfileForm, ContactForm, ProfileUpdateForm
from django.contrib.auth.decorators import login_required
from .utils.email_validator import EmailValidator
from django.db.models import Avg, Count
import requests
from smart_gym_project import settings
from . import models


def index(request):
    return render(request, 'home_info.html')

def auth_view(request):
    active_tab = 'login'
    login_errors = []
    register_errors = []

    if request.GET.get('tab') == 'register':
        active_tab = 'register'

    if request.method == 'POST':
        if request.POST.get('action') == 'login':
            if 'register_errors' not in request.session:
                request.session['register_errors'] = []
            
            if 'register_errors' in request.session:
                del request.session['register_errors']
            
            email = request.POST.get('email')
            password = request.POST.get('password')
            user = models.authenticate_user(email, password)

            if user:
                if user.status != "active":
                    login_errors.append("Your account is not active. Please contact support.")
                else:
                    request.session['user_id'] = user.id
                    request.session['role'] = user.role
                    pending_plan_id = request.session.pop('pending_membership_plan_id', None)
                    if pending_plan_id and user.role == "client":
                        return redirect('membership_confirm_get', plan_id=pending_plan_id)
                    if user.role == 'admin':
                        return redirect('admin_dashboard')
                    elif user.role == 'coach':
                        return redirect('home')
                    else:
                        return redirect('home')
            else:
                login_errors.append('Invalid email or password.')

        elif request.POST.get('action') == 'register':
            active_tab = 'register'
            
            if 'login_errors' not in request.session:
                request.session['login_errors'] = []
            
            if 'login_errors' in request.session:
                del request.session['login_errors']

            postData = {
                'full_name': request.POST.get('full_name'),
                'email': request.POST.get('email'),
                'password': request.POST.get('password'),
                'confirm_pw': request.POST.get('confirm_password'),
                'role': request.POST.get('role')
            }

            errors = models.register_validator(postData)

            if errors:
                register_errors = list(errors.values())
            else:
                user = models.create_user(postData)
                request.session['user_id'] = user.id
                request.session['role'] = user.role
                if user.role == 'coach':
                    return redirect('home')
                return redirect('home')
                pending_plan_id = request.session.pop('pending_membership_plan_id', None)
                if pending_plan_id and user.role == "client":
                    return redirect('membership_confirm_get', plan_id=pending_plan_id)
                return redirect('dashboard')

    return render(request, 'auth/login.html', {
        'active_tab': active_tab,
        'login_errors': login_errors,
        'register_errors': register_errors,
    })

def logout_view(request):
    request.session.flush()
    messages.success(request, 'Logged out successfully.')
    return redirect('login')

def membership_plans_view(request):
    current_user = None
    memberships = None
    if "user_id" in request.session:
        current_user = models.get_current_user(request.session["user_id"])
        memberships = models.get_user_memberships(current_user)
    plans = models.get_all_membership_plans()
    today_classes =  models.get_today_classes()
    context = {
        "plans": plans,
        "memberships": memberships,
        "current_user": current_user,
        "today_classes": today_classes,
    }
    return render(request, "membership.html", context)


def membership_confirmation_get(request, plan_id):
    if "user_id" not in request.session:
        request.session["pending_membership_plan_id"] = plan_id
        return redirect("login")
    current_user = models.get_current_user(request.session["user_id"])
    if current_user.role != "client":
        messages.error(request, "Only clients can join membership plans. Please register with a client account.")
        return redirect("membership_plans")
    selected_plan = models.get_membership_plan_by_id(plan_id)
    if selected_plan is None:
        messages.error(request, "Selected plan does not exist.")
        return redirect("membership_plans")
    plans = models.get_all_membership_plans()
    default_start = timezone.now().strftime("%Y-%m-%dT%H:%M")
    context = {
        "plans": plans,
        "selected_plan": selected_plan,
        "current_user": current_user,
        "form_data": {},
        "default_start": default_start,
    }
    return render(request, "Subscription.html", context)



def membership_confirmation_post(request):
    if request.method != "POST":
        return redirect("membership_plans")
    if "user_id" not in request.session:
        plan_id = request.POST.get("plan_id")
        if plan_id:
            request.session["pending_membership_plan_id"] = plan_id
        return redirect("login")
    current_user = models.get_current_user(request.session["user_id"])
    if current_user.role != "client":
        messages.error(request, "Only clients can join membership plans. Please register with a client account.")
        return redirect("membership_plans")
    errors = models.Membership.objects.validate_create(current_user, request.POST)
    if len(errors) > 0:
        for key in errors:
            messages.error(request, errors[key])
        plans = models.get_all_membership_plans()
        selected_plan_id = request.POST.get("plan_id")
        selected_plan = None
        if selected_plan_id:
            selected_plan = models.get_membership_plan_by_id(selected_plan_id)
        default_start = timezone.now().strftime("%Y-%m-%dT%H:%M")
        context = {
            "plans": plans,
            "selected_plan": selected_plan,
            "current_user": current_user,
            "form_data": request.POST,
            "default_start": default_start,
        }
        return render(request, "Subscription.html", context)
    membership = models.create_membership_from_post(current_user, request.POST)
    if membership is None:
        messages.error(request, "Unable to create membership. Please contact support.")
        plan_id = request.POST.get("plan_id")
        if plan_id:
            return redirect("membership_confirm_get", plan_id=plan_id)
        return redirect("membership_plans")
    messages.success(request, "Membership created successfully.")
    return redirect("dashboard")



def edit_membership_get(request, membership_id):
    if "user_id" not in request.session:
        return redirect("login")
    current_user = models.get_current_user(request.session["user_id"])
    membership = models.get_membership_for_user(membership_id, current_user)
    if membership is None:
        messages.error(request, "Membership not found.")
        return redirect("membership_plans")
    if not models.membership_can_modify(membership):
        messages.error(request, "This membership can no longer be modified.")
        return redirect("membership_plans")
    plans = models.get_all_membership_plans()
    context = {
        "membership": membership,
        "plans": plans,
    }
    return render(request, "edit_membership.html", context)


def edit_membership_post(request):
    if request.method != "POST":
        return redirect("membership_plans")
    if "user_id" not in request.session:
        return redirect("login")
    current_user = models.get_current_user(request.session["user_id"])
    membership_id = request.POST.get("membership_id")
    if not membership_id:
        messages.error(request, "Membership not found.")
        return redirect("membership_plans")
    membership = models.get_membership_for_user(membership_id, current_user)
    if membership is None:
        messages.error(request, "Membership not found.")
        return redirect("membership_plans")
    if not models.membership_can_modify(membership):
        messages.error(request, "This membership can no longer be modified.")
        return redirect("membership_plans")
    errors = models.Membership.objects.validate_update(membership, request.POST)
    if len(errors) > 0:
        for key in errors:
            messages.error(request, errors[key])
        return redirect("edit_membership_get", membership_id=membership.id)
    updated_membership = models.update_membership_from_post(membership, request.POST)
    if updated_membership is None:
        messages.error(request, "Unable to update membership. Please contact support.")
        return redirect("membership_plans")
    messages.success(request, "Membership updated successfully.")
    return redirect("membership_plans")


def cancel_membership_post(request):
    if request.method != "POST":
        return redirect("membership_plans")
    if "user_id" not in request.session:
        return redirect("login")
    current_user = models.get_current_user(request.session["user_id"])
    membership_id = request.POST.get("membership_id")
    if not membership_id:
        messages.error(request, "Membership not found.")
        return redirect("membership_plans")
    membership = models.get_membership_for_user(membership_id, current_user)
    if membership is None:
        messages.error(request, "Membership not found.")
        return redirect("membership_plans")
    if membership.status not in ["pending", "active"]:
        messages.error(request, "This membership cannot be cancelled.")
        return redirect("membership_plans")
    membership.status = "cancelled"
    membership.save()
    messages.success(request, "Membership cancelled successfully.")
    return redirect("membership_plans")


def trainer_classes_calendar_view(request):
    if "user_id" not in request.session:
        return redirect("login")

    current_user = models.get_current_user(request.session["user_id"])

    try:
        trainer = models.get_trainer_for_user(current_user)
    except models.Trainer.DoesNotExist:
        messages.error(request, "You don't have permisson to view this page.")
        return redirect("dashboard")

    if trainer is None:
        messages.error(request, "You don't have permisson to view this page.")
        return redirect("dashboard")

    week_start_str = request.GET.get("week_start")
    if week_start_str:
        try:
            base_date = datetime.strptime(week_start_str, "%Y-%m-%d").date()
        except ValueError:
            base_date = date.today()
    else:
        base_date = date.today()

    week_start = base_date - timedelta(days=base_date.weekday())
    week_end = week_start + timedelta(days=6)

    start = timezone.make_aware(
        datetime.combine(week_start, time.min),
        timezone.get_current_timezone()
    )

    end = start + timedelta(days=7)

    classes = models.get_trainer_classes_for_range(trainer, start, end)

    prev_week_start = week_start - timedelta(days=7)
    next_week_start = week_start + timedelta(days=7)

    now = timezone.localtime()
    print(now)
    context = {
        "trainer": trainer,
        "classes": classes,
        "week_start": week_start,
        "week_end": week_end,
        "prev_week_start": prev_week_start,
        "next_week_start": next_week_start,
        "now": now,
    }

    return render(request, "trainer_classes_calendar.html", context)

def trainer_create_class_post(request):
    if request.method != "POST":
        return redirect("trainer_classes_calendar")
    if "user_id" not in request.session:
        return redirect("login")
    current_user = models.get_current_user(request.session["user_id"])
    trainer = models.get_trainer_for_user(current_user)
    if trainer is None:
        messages.error(request, "Trainer not found.")
        return redirect("membership_plans")
    errors = models.GymClass.objects.validate_create(trainer, request.POST)
    if len(errors) > 0:
        for key in errors:
            messages.error(request, errors[key])
        return redirect("trainer_classes_calendar")
    models.create_gym_class_from_post(trainer, request.POST)
    messages.success(request, "Class created successfully.")
    return redirect("trainer_classes_calendar")


def classes_list_view(request, trainer_id=None):
    if "user_id" not in request.session:
        return redirect("login")

    current_user = models.get_current_user(request.session["user_id"])

    context = {}

    if trainer_id:
        try:
            trainer = models.Trainer.objects.select_related('user').get(id=trainer_id)
            classes = models.GymClass.objects.filter(trainer=trainer).order_by('start_time')
            context['trainer_filter'] = trainer.user.full_name
            context['preselected_trainer'] = trainer.user.full_name
            context['filtered_trainer_id'] = trainer_id 
        except models.Trainer.DoesNotExist:
            messages.error(request, "Trainer not found.")
            return redirect('trainers_list')
    else:
        classes = models.get_upcoming_classes()

    week_start_str = request.GET.get("week_start")
    if week_start_str:
        try:
            reference_date = datetime.strptime(week_start_str, "%Y-%m-%d").date()
        except ValueError:
            reference_date = date.today()
    else:
        reference_date = date.today()

    schedule, week_start = models.get_weekly_schedule_data(current_user, reference_date)

    prev_week_start = week_start - timedelta(days=7)
    next_week_start = week_start + timedelta(days=7)

    class_types_set = set()
    trainers_set = set()
    for day_classes in schedule.values():
        for cls in day_classes:
            class_types_set.add(cls["class_type"])
            trainers_set.add(cls["trainer_name"])

    active_membership = models.get_user_active_membership(current_user)
    can_book = current_user.role == "client" and active_membership is not None

    context.update({
        "current_user": current_user,
        "week_start": week_start,
        "prev_week_start": prev_week_start,
        "next_week_start": next_week_start,
        "monday_classes": schedule["monday"],
        "tuesday_classes": schedule["tuesday"],
        "wednesday_classes": schedule["wednesday"],
        "thursday_classes": schedule["thursday"],
        "friday_classes": schedule["friday"],
        "saturday_classes": schedule["saturday"],
        "sunday_classes": schedule["sunday"],
        "class_types": sorted(class_types_set),
        "trainers": sorted(trainers_set),
        "can_book": can_book,
        "classes": classes,
        "preselected_trainer": context.get('preselected_trainer'),
    })

    return render(request, "classes_list.html", context)


def class_booking_post(request):
    if request.method != "POST":
        return redirect("classes_list")
    if "user_id" not in request.session:
        return redirect("login")
    current_user = models.get_current_user(request.session["user_id"])
    gym_class_id = request.POST.get("gym_class_id")
    if not gym_class_id:
        messages.error(request, "Class not found.")
        return redirect("classes_list")
    gym_class = models.get_gym_class_by_id(gym_class_id)
    if gym_class is None:
        messages.error(request, "Class not found.")
        return redirect("classes_list")
    errors = models.ClassBooking.objects.validate_booking(current_user, gym_class)
    if len(errors) > 0:
        for key in errors:
            messages.error(request, errors[key])
        return redirect("classes_list")
    models.create_class_booking_for_user(current_user, gym_class)
    messages.success(request, "Class booked successfully.")
    return redirect("classes_list")

def about_page(request):
    return render(request, "about_us.html")

def contact_page(request):
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            name = form.cleaned_data['name']
            email = form.cleaned_data['email']
            subject_choice = form.cleaned_data['subject']
            message = form.cleaned_data['message']

            subject_map = {
                'general': 'General Inquiry',
                'coach': "I'm a Coach (Registration Help)",
                'gym_owner': "I'm a Gym Owner (Partnership)",
                'billing': 'Billing & Refunds',
                'technical': 'Technical Support',
            }

            admin_subject = f"[SmartGym X4] {subject_map.get(subject_choice, 'General')}"

            admin_message = f"""
New Contact Form Submission

Name: {name}
Email: {email}
Subject: {subject_map.get(subject_choice)}

Message:
{message}
"""

            try:
                send_mail(
                    admin_subject,
                    admin_message,
                    'SmartGym X4 <hello@resend.dev>',
                    ['hosamshaban2001@gmail.com'],
                    fail_silently=False,
                )

                send_mail(
                    'Thank you for contacting SmartGym X4!',
                    f"Dear {name},\n\nWe received your message and will reply within 24 hours.\n\nBest,\nSmartGym X4 Team",
                    'SmartGym X4 <hello@resend.dev>',
                    [email],
                    fail_silently=True,
                )

                messages.success(request, 'Your message has been sent successfully!')
                return redirect('contact')

            except Exception as e:
                messages.error(request, 'Failed to send message. Please try again.')
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, error)
    else:
        form = ContactForm()

    return render(request, 'contact_page.html', {'form': form})

def trainers_list_view(request):
    from django.db.models import Avg, Count
    
    trainers = models.Trainer.objects.select_related('user').all()
    
    for trainer in trainers:
        trainer_with_stats = models.Trainer.objects.filter(
            id=trainer.id
        ).annotate(
            avg_rating=Avg('reviews__rating'),
            reviews_count=Count('reviews')
        ).first()
        
        if trainer_with_stats.avg_rating:
            trainer.avg_rating = round(float(trainer_with_stats.avg_rating), 1)
        else:
            trainer.avg_rating = 0.0
            
        trainer.reviews_count = trainer_with_stats.reviews_count or 0
        
        print(f"{trainer.user.full_name}: {trainer.avg_rating} ({trainer.reviews_count})")
    
    context = {'trainers': trainers}
    return render(request, 'trainers_list.html', context)

def trainer_attendance_get(request, gym_class_id):
    if "user_id" not in request.session:
        return redirect("login")
    current_user = models.get_current_user(request.session["user_id"])
    trainer = models.get_trainer_for_user(current_user)
    if trainer is None:
        messages.error(request, "Trainer not found.")
        return redirect("membership_plans")
    gym_class = models.get_gym_class_for_trainer(gym_class_id, trainer)
    if gym_class is None:
        messages.error(request, "Class not found.")
        return redirect("trainer_classes_calendar")
    errors = models.Attendance.objects.validate_attendance_submission(trainer, gym_class)
    if len(errors) > 0:
        for key in errors:
            messages.error(request, errors[key])
        return redirect("trainer_classes_calendar")

    bookings = models.get_class_bookings_for_attendance(gym_class)
    attendance_records = models.get_attendance_for_class(gym_class)

    attendance_by_user = {}
    for a in attendance_records:
        attendance_by_user[a.user_id] = a

    for b in bookings:
        existing_attendance = attendance_by_user.get(b.user_id)
        if existing_attendance:
            b.existing_status = existing_attendance.status
        else:
            b.existing_status = ""

    context = {
        "trainer": trainer,
        "gym_class": gym_class,
        "bookings": bookings,
        "attendance_by_user": attendance_by_user,
    }
    return render(request, "trainer_attendance.html", context)


def trainer_attendance_post(request):
    if request.method != "POST":
        return redirect("trainer_classes_calendar")
    if "user_id" not in request.session:
        return redirect("login")
    current_user = models.get_current_user(request.session["user_id"])
    trainer = models.get_trainer_for_user(current_user)
    if trainer is None:
        messages.error(request, "Trainer not found.")
        return redirect("membership_plans")
    gym_class_id = request.POST.get("gym_class_id")
    if not gym_class_id:
        messages.error(request, "Class not found.")
        return redirect("trainer_classes_calendar")
    gym_class = models.get_gym_class_for_trainer(gym_class_id, trainer)
    if gym_class is None:
        messages.error(request, "Class not found.")
        return redirect("trainer_classes_calendar")
    errors = models.Attendance.objects.validate_attendance_submission(trainer, gym_class)
    if len(errors) > 0:
        for key in errors:
            messages.error(request, errors[key])
        return redirect("trainer_attendance_get", gym_class_id=gym_class.id)
    bookings = models.get_class_bookings_for_attendance(gym_class)
    attendance_dict = {}
    for booking in bookings:
        key = "attendance_" + str(booking.user.id)
        status = request.POST.get(key)
        if status not in ["present", "absent"]:
            status = "absent"
        attendance_dict[booking.user.id] = status
    models.save_class_attendance(gym_class, attendance_dict)
    messages.success(request, "Attendance saved successfully.")
    return redirect("trainer_attendance_get", gym_class_id=gym_class.id)

@csrf_exempt
def validate_email_api(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            email = data.get('email', '')
            
            api_key = settings.EMAIL_VALIDATION_API_KEY
            url = f'https://emailvalidation.abstractapi.com/v1/?api_key={api_key}&email={email}'
            
            response = requests.get(url, timeout=5)
            
            if response.status_code == 200:
                result = response.json()
                return JsonResponse({
                    'is_valid': result.get('deliverability') != 'UNDELIVERABLE',
                    'is_valid_format': result.get('is_valid_format', {}).get('value', False),
                    'is_mx_found': result.get('is_mx_found', {}).get('value', False),
                    'is_disposable': result.get('is_disposable_email', {}).get('value', False),
                    'quality_score': result.get('quality_score', 0),
                    'message': 'Email validation completed'
                })
            else:
                return JsonResponse({'error': 'API request failed'}, status=500)
                
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)
    
    return JsonResponse({'error': 'Invalid request method'}, status=405)

#def dashboard_page(request):
#    return render(request, "admin_dashboard.html")


def profile_view(request):
    if 'user_id' not in request.session:
        return redirect('login')

    try:
        user = models.User.objects.get(id=request.session['user_id'])
    except models.User.DoesNotExist:
        return redirect('login')

    trainer = None
    if user.role == 'coach':
        trainer = models.Trainer.objects.get(user=user)

    context = {
        'user': user,
        'trainer': trainer,
    }
    return render(request, 'profile_view.html', context)


def profile_edit_view(request):
    if 'user_id' not in request.session:
        return redirect('login')

    try:
        user = models.User.objects.get(id=request.session['user_id'])
    except models.User.DoesNotExist:
        return redirect('login')

    if request.method == 'POST':
        profile_form = ProfileUpdateForm(request.POST, request.FILES, instance=user)
        coach_form = None
        if user.role == 'coach':
            try:
                trainer = models.Trainer.objects.get(user=user)
                coach_form = CoachProfileForm(request.POST, instance=trainer)
            except models.Trainer.DoesNotExist:
                coach_form = CoachProfileForm(request.POST)

        if profile_form.is_valid() and (coach_form is None or coach_form.is_valid()):
            profile_form.save()
            if coach_form:
                coach_form.save()
            messages.success(request, 'Profile updated successfully!')
            return redirect('profile')
    else:
        profile_form = ProfileUpdateForm(instance=user)
        coach_form = None
        if user.role == 'coach':
            try:
                trainer = models.Trainer.objects.get(user=user)
                coach_form = CoachProfileForm(instance=trainer)
            except models.Trainer.DoesNotExist:
                coach_form = CoachProfileForm()

    context = {
        'user': user,
        'profile_form': profile_form,
        'coach_form': coach_form,
    }
    
    return render(request, 'profile_edit.html', context)


def dashboard_view(request):
    if "user_id" not in request.session:
        return redirect("login")

    current_user = models.get_current_user(request.session["user_id"])
    if current_user is None:
        return redirect("login")

    if current_user.role == "coach":
        data = models.get_coach_dashboard_data(current_user)
        dashboard_role = "coach"
    else:
        data = models.get_client_dashboard_data(current_user)
        dashboard_role = "client"

    context = {
        "current_user": current_user,
        "dashboard_role": dashboard_role,
    }
    context.update(data)
    return render(request, "user_dashboard.html", context)



def class_booking_cancel_post(request):
    if request.method != "POST":
        return redirect("classes_list")
    if "user_id" not in request.session:
        return redirect("login")
    current_user = models.get_current_user(request.session["user_id"])
    gym_class_id = request.POST.get("gym_class_id")
    if not gym_class_id:
        messages.error(request, "Class not found.")
        return redirect("classes_list")
    gym_class = models.get_gym_class_by_id(gym_class_id)
    if gym_class is None:
        messages.error(request, "Class not found.")
        return redirect("classes_list")
    now = timezone.now()
    if gym_class.start_time <= now:
        messages.error(request, "You cannot cancel a class that has already started.")
        return redirect("classes_list")
    booking = models.ClassBooking.objects.filter(user=current_user, gym_class=gym_class).first()
    if booking is None:
        messages.error(request, "Booking not found.")
        return redirect("classes_list")
    booking.delete()
    messages.success(request, "Class booking cancelled successfully.")
    return redirect("classes_list")


def trainer_edit_class_get(request, gym_class_id):
    if "user_id" not in request.session:
        return redirect("login")

    current_user = models.get_current_user(request.session["user_id"])
    trainer = models.get_trainer_for_user(current_user)
    if trainer is None:
        messages.error(request, "Trainer not found.")
        return redirect("dashboard")

    gym_class = models.get_gym_class_for_trainer(gym_class_id, trainer)
    if gym_class is None:
        messages.error(request, "Class not found.")
        return redirect("trainer_classes_calendar")

    context = {
        "trainer": trainer,
        "gym_class": gym_class,
    }
    return render(request, "trainer_edit_class.html", context)


def trainer_edit_class_post(request):
    if request.method != "POST":
        return redirect("trainer_classes_calendar")

    if "user_id" not in request.session:
        return redirect("login")

    current_user = models.get_current_user(request.session["user_id"])
    trainer = models.get_trainer_for_user(current_user)
    if trainer is None:
        messages.error(request, "Trainer not found.")
        return redirect("dashboard")

    gym_class_id = request.POST.get("gym_class_id")
    if not gym_class_id:
        messages.error(request, "Class not found.")
        return redirect("trainer_classes_calendar")

    gym_class = models.get_gym_class_for_trainer(gym_class_id, trainer)
    if gym_class is None:
        messages.error(request, "Class not found.")
        return redirect("trainer_classes_calendar")

    errors = models.GymClass.objects.validate_update(trainer, gym_class, request.POST)
    if errors:
        for key in errors:
            messages.error(request, errors[key])
        return redirect("trainer_edit_class_get", gym_class_id=gym_class.id)

    models.update_gym_class_from_post(gym_class, request.POST)
    messages.success(request, "Class updated successfully.")
    return redirect("trainer_classes_calendar")




def trainer_cancel_class_post(request):
    if request.method != "POST":
        return redirect("trainer_classes_calendar")

    if "user_id" not in request.session:
        return redirect("login")

    current_user = models.get_current_user(request.session["user_id"])
    trainer = models.get_trainer_for_user(current_user)
    if trainer is None:
        messages.error(request, "Trainer not found.")
        return redirect("dashboard")

    gym_class_id = request.POST.get("gym_class_id")
    if not gym_class_id:
        messages.error(request, "Class not found.")
        return redirect("trainer_classes_calendar")

    gym_class = models.get_gym_class_for_trainer(gym_class_id, trainer)
    if gym_class is None:
        messages.error(request, "Class not found.")
        return redirect("trainer_classes_calendar")

    errors = models.GymClass.objects.validate_trainer_cancel(trainer, gym_class)
    if errors:
        for key in errors:
            messages.error(request, errors[key])
        return redirect("trainer_classes_calendar")

    models.cancel_class(gym_class)
    messages.success(request, "Class cancelled successfully.")
    return redirect("trainer_classes_calendar")



def admin_dashboard_view(request):
    current_user = models.get_logged_user(request)
    if not current_user or current_user.role != "admin":
        return redirect("home")

    dashboard_data = models.get_admin_dashboard_data()
    coaches = models.get_admin_coaches_list()
    clients = models.get_admin_clients_list()
    membership_plans = models.get_all_membership_plans()
    bookings_classes = models.get_admin_bookings_data()
    revenue_data = models.get_admin_revenue_data()

    section = request.GET.get("section", "dashboard")

    context = {
        "dashboard_data": dashboard_data,
        "coaches": coaches,
        "clients": clients,
        "membership_plans": membership_plans,
        "bookings_classes": bookings_classes,
        "revenue_data": revenue_data,
        "section": section,
    }
    return render(request, "admin_dashboard.html", context)


def admin_coach_save_post(request):
    if request.method != "POST":
        return redirect(reverse("admin_dashboard") + "?section=coaches")

    current_user = models.get_logged_user(request)
    if not current_user or current_user.role != "admin":
        messages.error(request, "You are not allowed to access admin page.")
        return redirect("dashboard")

    coach_id = request.POST.get("coach_id")
    trainer = models.get_trainer_by_id(coach_id) if coach_id else None

    errors = models.validate_admin_coach_post(request.POST, trainer=trainer)
    if errors:
        for msg in errors.values():
            messages.error(request, msg)
        return redirect(reverse("admin_dashboard") + "?section=coaches")

    if trainer:
        old_status = trainer.status
        updated_trainer = models.update_admin_coach_from_post(trainer, request.POST)

        if old_status == "pending" and updated_trainer.status == "active":
            try:
                send_mail(
                    "Your SmartGym X4 coach account has been approved",
                    f"Dear {updated_trainer.user.full_name},\n\n"
                    "Your coach account on SmartGym X4 has been approved.\n"
                    "You can now log in and start using the platform.\n\n"
                    "Best regards,\nSmartGym X4 Team",
                    "SmartGym X4 <hello@resend.dev>",
                    [updated_trainer.user.email],
                    fail_silently=False,
                )
            except Exception:
                messages.error(
                    request,
                    "Coach status updated, but the approval email could not be sent."
                )

        messages.success(request, "Coach updated successfully.")
    else:
        models.create_admin_coach_from_post(request.POST)
        messages.success(request, "Coach created successfully.")

    return redirect(reverse("admin_dashboard") + "?section=coaches")


def admin_client_save(request):
    current_user = models.get_logged_user(request)
    if not current_user or current_user.role != "admin":
        return redirect("home")

    if request.method != "POST":
        return redirect(reverse("admin_dashboard") + "?section=clients")

    client_id = request.POST.get("client_id") or ""
    if client_id:
        client = models.get_client_by_id(client_id)
        if client is None:
            messages.error(request, "Client not found.")
            return redirect(reverse("admin_dashboard") + "?section=clients")

        errors = models.validate_admin_client_post(request.POST, user_instance=client)
        if errors:
            for msg in errors.values():
                messages.error(request, msg)
            return redirect(reverse("admin_dashboard") + "?section=clients")

        models.update_admin_client_from_post(client, request.POST)
        messages.success(request, "Client updated successfully.")
    else:
        errors = models.validate_admin_client_post(request.POST, user_instance=None)
        if errors:
            for msg in errors.values():
                messages.error(request, msg)
            return redirect(reverse("admin_dashboard") + "?section=clients")

        models.create_admin_client_from_post(request.POST)
        messages.success(request, "Client created successfully.")

    return redirect(reverse("admin_dashboard") + "?section=clients")


def admin_cancel_class_post(request, gym_class_id):
    current_user = models.get_logged_user(request)
    if not current_user or current_user.role != "admin":
        return redirect("home")

    if request.method != "POST":
        return redirect(reverse("admin_dashboard") + "?section=bookings")

    gym_class = models.get_gym_class_by_id(gym_class_id)
    errors = models.validate_admin_cancel_class(gym_class)
    if errors:
        for msg in errors.values():
            messages.error(request, msg)
        return redirect(reverse("admin_dashboard") + "?section=bookings")

    models.cancel_class(gym_class)
    messages.success(request, "Class cancelled successfully.")
    return redirect(reverse("admin_dashboard") + "?section=bookings")


def admin_cancel_booking_post(request, booking_id):
    current_user = models.get_logged_user(request)
    if not current_user or current_user.role != "admin":
        return redirect("home")

    if request.method != "POST":
        return redirect(reverse("admin_dashboard") + "?section=bookings")

    booking = models.get_booking_by_id(booking_id)
    errors = models.validate_admin_booking_cancel(booking)
    if errors:
        for msg in errors.values():
            messages.error(request, msg)
        return redirect(reverse("admin_dashboard") + "?section=bookings")

    if booking:
        models.cancel_booking_for_user(booking.user, booking.gym_class)
        messages.success(request, "Booking cancelled successfully.")

    return redirect(reverse("admin_dashboard") + "?section=bookings")



def admin_membership_plan_save(request):
    current_user = models.get_logged_user(request)
    if not current_user or current_user.role != "admin":
        return redirect("home")

    if request.method != "POST":
        return redirect(reverse("admin_dashboard") + "?section=plans")

    plan_id = request.POST.get("plan_id") or ""

    if plan_id:
        plan = models.get_membership_plan_by_id(plan_id)
        if plan is None:
            messages.error(request, "Membership plan not found.")
            return redirect(reverse("admin_dashboard") + "?section=plans")

        errors = models.validate_admin_membership_plan_post(request.POST, plan_instance=plan)
        if errors:
            for msg in errors.values():
                messages.error(request, msg)
            return redirect(reverse("admin_dashboard") + "?section=plans")

        models.update_admin_membership_plan_from_post(plan, request.POST)
        messages.success(request, "Membership plan updated successfully.")
    else:
        errors = models.validate_admin_membership_plan_post(request.POST, plan_instance=None)
        if errors:
            for msg in errors.values():
                messages.error(request, msg)
            return redirect(reverse("admin_dashboard") + "?section=plans")

        models.create_admin_membership_plan_from_post(request.POST)
        messages.success(request, "Membership plan created successfully.")

    return redirect(reverse("admin_dashboard") + "?section=plans")






def admin_cancel_class_post(request, gym_class_id):
    current_user = models.get_logged_user(request)
    if not current_user or current_user.role != "admin":
        return redirect("home")

    if request.method != "POST":
        return redirect(reverse("admin_dashboard") + "?section=bookings")

    gym_class = models.get_gym_class_by_id(gym_class_id)
    errors = models.validate_admin_cancel_class(gym_class)
    if errors:
        for msg in errors.values():
            messages.error(request, msg)
        return redirect(reverse("admin_dashboard") + "?section=bookings")

    models.cancel_class(gym_class)
    messages.success(request, "Class cancelled successfully.")
    return redirect(reverse("admin_dashboard") + "?section=bookings")


def admin_cancel_booking_post(request, booking_id):
    current_user = models.get_logged_user(request)
    if not current_user or current_user.role != "admin":
        return redirect("home")

    if request.method != "POST":
        return redirect(reverse("admin_dashboard") + "?section=bookings")

    booking = models.get_booking_by_id(booking_id)
    errors = models.validate_admin_booking_cancel(booking)
    if errors:
        for msg in errors.values():
            messages.error(request, msg)
        return redirect(reverse("admin_dashboard") + "?section=bookings")

    if booking:
        models.cancel_booking_for_user(booking.user, booking.gym_class)
        messages.success(request, "Booking cancelled successfully.")

    return redirect(reverse("admin_dashboard") + "?section=bookings")



def admin_membership_plan_save(request):
    current_user = models.get_logged_user(request)
    if not current_user or current_user.role != "admin":
        return redirect("home")

    if request.method != "POST":
        return redirect(reverse("admin_dashboard") + "?section=plans")

    plan_id = request.POST.get("plan_id") or ""

    if plan_id:
        plan = models.get_membership_plan_by_id(plan_id)
        if plan is None:
            messages.error(request, "Membership plan not found.")
            return redirect(reverse("admin_dashboard") + "?section=plans")

        errors = models.validate_admin_membership_plan_post(request.POST, plan_instance=plan)
        if errors:
            for msg in errors.values():
                messages.error(request, msg)
            return redirect(reverse("admin_dashboard") + "?section=plans")

        models.update_admin_membership_plan_from_post(plan, request.POST)
        messages.success(request, "Membership plan updated successfully.")
    else:
        errors = models.validate_admin_membership_plan_post(request.POST, plan_instance=None)
        if errors:
            for msg in errors.values():
                messages.error(request, msg)
            return redirect(reverse("admin_dashboard") + "?section=plans")

        models.create_admin_membership_plan_from_post(request.POST)
        messages.success(request, "Membership plan created successfully.")

    return redirect(reverse("admin_dashboard") + "?section=plans")





def rate_trainer(request, trainer_id):
    if 'user_id' not in request.session:
        messages.error(request, "Please login to rate a trainer.")
        return redirect('login') 
    
    try:
        user_id = request.session['user_id']
        current_user = models.get_current_user(user_id)
        
        if not current_user:
            messages.error(request, "User not found. Please login again.")
            del request.session['user_id']
            return redirect('login')
            
    except Exception as e:
        messages.error(request, f"Error: {str(e)}")
        return redirect('login')
    
    trainer = get_object_or_404(models.Trainer, id=trainer_id)
    
    try:
        existing_review = models.TrainerReview.objects.filter(
            trainer=trainer, 
            user=current_user
        ).first()
        
        if existing_review and request.method != 'POST':
            messages.info(request, f"You already rated this trainer: {existing_review.rating} stars")
            context = {
                'trainer': trainer,
                'existing_rating': existing_review.rating,
                'existing_comment': existing_review.comment
            }
            return render(request, "rate_trainer.html", context)
            
    except Exception as e:
        messages.error(request, f"Error checking existing review: {str(e)}")
    
    if request.method == "POST":
        rating = request.POST.get("rating")
        comment = request.POST.get("comment", "").strip()
        
        if not rating:
            messages.error(request, "Please select a rating.")
        elif not rating.isdigit():
            messages.error(request, "Invalid rating value.")
        elif int(rating) < 1 or int(rating) > 5:
            messages.error(request, "Rating must be between 1 and 5.")
        else:
            try:
                existing_review = models.TrainerReview.objects.filter(
                    trainer=trainer, 
                    user=current_user
                ).first()
                
                if existing_review:
                    existing_review.rating = int(rating)
                    existing_review.comment = comment
                    existing_review.save()
                    messages.success(request, "Your rating has been updated!")
                else:
                    models.TrainerReview.objects.create(
                        trainer=trainer,
                        user=current_user,
                        rating=int(rating),
                        comment=comment
                    )
                    messages.success(request, "Thank you! Your review has been submitted.")
                
                return redirect('trainers_list')
                
            except Exception as e:
                messages.error(request, f"Error saving review: {str(e)}")
    
    context = {
        'trainer': trainer,
    }
    return render(request, "rate_trainer.html", context)
