from django.shortcuts import render, redirect
from django.contrib import messages
from . import models

def index(request):
    return render(request, 'home_info.html')

def auth_view(request):
    active_tab = 'login'
    errors = {}

    if request.method == 'POST':
        if request.POST.get('action') == 'login':
            email = request.POST.get('email')
            password = request.POST.get('password')
            user = models.authenticate_user(email, password)
            if user:
                request.session['user_id'] = user.id
                request.session['role'] = user.role
                messages.success(request, 'Login successful!')
                if user.role == 'admin':
                    return redirect('admin_dashboard')
                elif user.role == 'coach':
                    return redirect('coach_dashboard')
                else:
                    return redirect('client_dashboard')
            else:
                messages.error(request, 'Invalid email or password.')

        elif request.POST.get('action') == 'register':
            active_tab = 'register'
            postData = {
                'full_name': request.POST.get('full_name'),
                'email': request.POST.get('email'),
                'password': request.POST.get('password'),
                'confirm_pw': request.POST.get('confirm_password'),
                'role': request.POST.get('role')
            }
            errors = models.register_validator(postData)
            if errors:
                for key, value in errors.items():
                    messages.error(request, value)
            else:
                user = models.create_user(postData)
                request.session['user_id'] = user.id
                request.session['role'] = user.role
                messages.success(request, 'Registration successful! Welcome.')
                if user.role == 'coach':
                    return redirect('coach_setup')
                return redirect('login')

    return render(request, 'auth/login.html', {
        'active_tab': active_tab,
        'errors': errors
    })


def membership_plans(request):
    if "user_id" not in request.session:
        return redirect("login")
    current_user = models.get_current_user(request.session["user_id"])
    if current_user is None:
        messages.error(request, "User not found.")
        return redirect("login")
    if request.method == "POST":
        errors = models.Membership.objects.validate_create(current_user, request.POST)
        if len(errors) > 0:
            for key in errors:
                messages.error(request, errors[key])
            return redirect("membership_plans")
        membership = models.create_membership_from_post(current_user, request.POST)
        if membership is None:
            messages.error(request, "Unable to create membership. Please contact support.")
            return redirect("membership_plans")
        messages.success(request, "Membership created successfully.")
        return redirect("membership_plans")
    plans = models.get_all_membership_plans()
    memberships = models.get_user_memberships(current_user)
    context = {
        "plans": plans,
        "memberships": memberships,
    }
    return render(request, "membership_plans.html", context)