import re
from django.db import models
from django.contrib.auth.hashers import make_password, check_password
from datetime import date, datetime, timedelta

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


def register_validator(postData):
    errors = {}
    EMAIL_REGEX = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
    PHONE_REGEX = re.compile(r'^\+?[0-9]{10,15}$')
    today = date.today()

    if 'full_name' in postData and (len(postData['full_name']) < 2 or not postData['full_name'].replace(' ', '').isalpha()):
        errors['full_name'] = "Full name must be at least 2 letters and contain only letters."

    if 'email' in postData:
        if not EMAIL_REGEX.match(postData['email']):
            errors['email'] = "Invalid email format."
        elif User.objects.filter(email=postData['email']).exists():
            errors['email_unique'] = "Email already registered."

    if 'password' in postData and len(postData['password']) < 8:
        errors['password'] = "Password must be at least 8 characters."

    if 'password' in postData and 'confirm_password' in postData and postData['password'] != postData['confirm_password']:
        errors['confirm_password'] = "Passwords do not match."

    if 'phone' in postData and not PHONE_REGEX.match(postData['phone']):
        errors['phone'] = "Invalid phone number format (e.g., +1234567890)."

    if 'role' in postData and postData['role'] not in ['client', 'coach']:
        errors['role'] = "Invalid role. Must be 'client' or 'coach'."

    return errors


def create_user(postData):
    password_hash = make_password(postData['password'])
    user = User.objects.create(
        full_name=postData.get('full_name', ''),
        email=postData['email'],
        password_hash=password_hash,
        role=postData.get('role', 'client'),
        phone=postData.get('phone', '')
    )
    if user.role == 'coach':
        Trainer.objects.create(user=user, specialization='', bio='')
    return user

def authenticate_user(email, password):
    try:
        user = User.objects.filter(email=email).first()
        if user and check_password(password, user.password_hash):
            return user
        return None
    except Exception as e:
        print(f"Authentication error: {e}")
        return None
    
def get_logged_user(request):
    if "user_id" in request.session:
        try:
            return User.objects.get(id=request.session['user_id'])
        except User.DoesNotExist:
            return None
    return None    


def trainer_validator(postData):
    errors = {}
    if 'specialization' in postData and len(postData['specialization']) < 3:
        errors['specialization'] = "Specialization must be at least 3 characters."

    return errors

def create_trainer(user_id, postData):
    user = User.objects.get(id=user_id)
    trainer = Trainer.objects.create(
        user=user,
        specialization=postData.get('specialization', ''),
        bio=postData.get('bio', '')
    )
    return trainer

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