from django.shortcuts import render, redirect
from django.contrib import messages
from . import models

def auth_view(request):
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
                return redirect('client_dashboard')

    return render(request, 'login.html')