from django.db import models
from datetime import datetime, timedelta

class UserManager(models.Manager):
    pass

class MembershipManager(models.Manager):
    def validate_create(self, user, post_data):
        errors = {}
        if "plan_id" not in post_data or not post_data["plan_id"]:
            errors["plan_id"] = "Membership plan is required."
            return errors
        if "start_date" not in post_data or not post_data["start_date"]:
            errors["start_date"] = "Start date is required."
            return errors
        
        try:
            plan = MembershipPlan.objects.get(id=post_data["plan_id"])
        except MembershipPlan.DoesNotExist:
            errors["plan_id"] = "Selected plan does not exist."
            return errors
        try:
            start_date_value = datetime.fromisoformat(post_data["start_date"])
        except ValueError:
            errors["start_date"] = "Invalid start date format."
            return errors
        now = datetime.now()
        if start_date_value < now:
            errors["start_date"] = "Start date must be in the future or now."
        existing = self.filter(user=user, status__in=["pending", "active"])
        if existing.exists():
            errors["membership"] = "You already have an active or upcoming membership."
        return errors

    def validate_update(self, membership, post_data):
        errors = {}
        if "plan_id" not in post_data or not post_data["plan_id"]:
            errors["plan_id"] = "Membership plan is required."
            return errors
        if "start_date" not in post_data or not post_data["start_date"]:
            errors["start_date"] = "Start date is required."
            return errors
        try:
            plan = MembershipPlan.objects.get(id=post_data["plan_id"])
        except MembershipPlan.DoesNotExist:
            errors["plan_id"] = "Selected plan does not exist."
            return errors
        try:
            start_date_value = datetime.fromisoformat(post_data["start_date"])
        except ValueError:
            errors["start_date"] = "Invalid start date format."
            return errors
        now = datetime.now()
        if start_date_value < now:
            errors["start_date"] = "Start date must be in the future or now."
        if not membership_can_modify(membership):
            errors["membership"] = "This membership can no longer be modified."
        return errors


class User(models.Model):
    full_name = models.CharField(max_length=100, null=True, blank=True)
    email = models.CharField(max_length=100, unique=True)
    password_hash = models.CharField(max_length=255, null=True, blank=True)
    role = models.CharField(max_length=100, null=True, blank=True)
    phone = models.CharField(max_length=20, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class MembershipPlan(models.Model):
    name = models.CharField(max_length=50, null=True, blank=True)
    duration_days = models.IntegerField(null=True, blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    plan_type = models.CharField(max_length=45, null=True, blank=True)
    sessions_count = models.IntegerField(null=True, blank=True)




class Membership(models.Model):
    user = models.ForeignKey(User, on_delete=models.DO_NOTHING, null=True, blank=True)
    plan = models.ForeignKey(MembershipPlan, on_delete=models.DO_NOTHING, null=True, blank=True)
    start_date = models.DateTimeField(null=True, blank=True)
    end_date = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=45, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    remaining_sessions = models.IntegerField(null=True, blank=True)
    objects = MembershipManager()


class Trainer(models.Model):
    user = models.ForeignKey(User, on_delete=models.DO_NOTHING, null=True, blank=True)
    specialization = models.CharField(max_length=100, null=True, blank=True)
    bio = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class GymClass(models.Model):
    name = models.CharField(max_length=100, null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    trainer = models.ForeignKey(Trainer, on_delete=models.DO_NOTHING, null=True, blank=True)
    start_time = models.DateTimeField(null=True, blank=True)
    end_time = models.DateTimeField(null=True, blank=True)
    capacity = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class_type = models.CharField(max_length=45, null=True, blank=True)


class ClassBooking(models.Model):
    user = models.ForeignKey(User, on_delete=models.DO_NOTHING, null=True, blank=True)
    gym_class = models.ForeignKey(GymClass, on_delete=models.DO_NOTHING, null=True, blank=True)
    booking_time = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=45, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class Attendance(models.Model):
    user = models.ForeignKey(User, on_delete=models.DO_NOTHING, null=True, blank=True)
    gym_class = models.ForeignKey(GymClass, on_delete=models.DO_NOTHING, null=True, blank=True)
    attendance_time = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=45, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)



    
def membership_can_modify(membership):
    now = datetime.now()
    if membership.status not in ["pending", "active"]:
        return False
    if now < membership.start_date:
        return True
    if membership.start_date <= now <= membership.start_date + timedelta(hours=24):
        return True
    return False


def create_membership_from_post(user, post_data):
    plan = MembershipPlan.objects.get(id=post_data["plan_id"])
    start_date_value = datetime.fromisoformat(post_data["start_date"])
    now = datetime.now()
    status = "pending" if start_date_value > now else "active"
    end_date_value = None
    remaining_sessions_value = None
    if plan.plan_type == "time":
        if plan.duration_days is None:
            return None
        end_date_value = start_date_value + timedelta(days=plan.duration_days)
    if plan.plan_type == "sessions":
        if plan.sessions_count is None:
            return None
        remaining_sessions_value = plan.sessions_count
    membership = Membership.objects.create(
        user=user,
        plan=plan,
        start_date=start_date_value,
        end_date=end_date_value,
        status=status,
        remaining_sessions=remaining_sessions_value,
    )
    return membership


def update_membership_from_post(membership, post_data):
    plan = MembershipPlan.objects.get(id=post_data["plan_id"])
    start_date_value = datetime.fromisoformat(post_data["start_date"])
    now = datetime.now()
    status = "pending" if start_date_value > now else "active"
    end_date_value = None
    remaining_sessions_value = membership.remaining_sessions
    if plan.plan_type == "time":
        if plan.duration_days is None:
            return None
        end_date_value = start_date_value + timedelta(days=plan.duration_days)
        remaining_sessions_value = None
    if plan.plan_type == "sessions":
        if plan.sessions_count is None:
            return None
        remaining_sessions_value = plan.sessions_count
        end_date_value = None
    membership.plan = plan
    membership.start_date = start_date_value
    membership.end_date = end_date_value
    membership.status = status
    membership.remaining_sessions = remaining_sessions_value
    membership.save()
    return membership




def get_current_user(user_id):
    try:
        return User.objects.get(id=user_id)
    except User.DoesNotExist:
        return None


def get_all_membership_plans():
    return MembershipPlan.objects.all().order_by("price")


def get_user_memberships(user):
    return Membership.objects.filter(user=user).order_by("-start_date")


def get_membership_for_user(membership_id, user):
    try:
        return Membership.objects.get(id=membership_id, user=user)
    except Membership.DoesNotExist:
        return None







	
	
	
