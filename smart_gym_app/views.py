
from django.shortcuts import render, redirect
from django.contrib import messages
from . import models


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








