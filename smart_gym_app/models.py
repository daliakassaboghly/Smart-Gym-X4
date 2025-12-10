from django.db import models
from django.contrib.auth.hashers import make_password, check_password
from datetime import datetime, timedelta, date, time, timezone as dt_timezone
from django.utils import timezone

from decimal import Decimal
from django.db.models import Case, When, IntegerField
from django.db.models import Sum, Count
from django.db import transaction, IntegrityError
from django.utils.crypto import get_random_string
import pytz
import re
from django.db.models import Avg

LOCAL_TZ = pytz.timezone("Asia/Jerusalem")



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
        raw_date = post_data["start_date"]

        try:
            if "T" in raw_date:
                start_date_value = datetime.strptime(raw_date, "%Y-%m-%dT%H:%M")
            else:
                start_date_value = datetime.strptime(raw_date, "%Y-%m-%d")
        except ValueError:
            errors["start_date"] = "Invalid start date format."
            return errors
        now = timezone.now()

        if timezone.is_naive(start_date_value):
            start_date_value = timezone.make_aware(
                start_date_value,
                timezone.get_current_timezone()
            )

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
        raw_date = post_data["start_date"]

        try:
            if "T" in raw_date:
                start_date_value = datetime.strptime(raw_date, "%Y-%m-%dT%H:%M")
            else:
                start_date_value = datetime.strptime(raw_date, "%Y-%m-%d")
        except ValueError:
            errors["start_date"] = "Invalid start date format."
            return errors
        now = timezone.now()

        if timezone.is_naive(start_date_value):
            start_date_value = timezone.make_aware(
                start_date_value,
                timezone.get_current_timezone()
            )

        if start_date_value < now:
            errors["start_date"] = "Start date must be in the future or now."
        if not membership_can_modify(membership):
            errors["membership"] = "This membership can no longer be modified."
        return errors

class GymClassManager(models.Manager):
    def validate_create(self, trainer, post_data):
        errors = {}
        if "name" not in post_data or not post_data["name"]:
            errors["name"] = "Class name is required."
            return errors
        if "start_time" not in post_data or not post_data["start_time"]:
            errors["start_time"] = "Start time is required."
            return errors
        if "end_time" not in post_data or not post_data["end_time"]:
            errors["end_time"] = "End time is required."
            return errors
        if "capacity" not in post_data or not post_data["capacity"]:
            errors["capacity"] = "Capacity is required."
            return errors
        if "class_type" not in post_data or not post_data["class_type"]:
            errors["class_type"] = "Class type is required."
            return errors
        try:
            raw_start = post_data["start_time"]
            if "T" in raw_start:
                start_time_value = datetime.strptime(raw_start, "%Y-%m-%dT%H:%M")
            else:
                start_time_value = datetime.strptime(raw_start, "%Y-%m-%d %H:%M")
        except ValueError:
            errors["start_time"] = "Invalid start time format."
            return errors

        try:
            raw_end = post_data["end_time"]
            if "T" in raw_end:
                end_time_value = datetime.strptime(raw_end, "%Y-%m-%dT%H:%M")
            else:
                end_time_value = datetime.strptime(raw_end, "%Y-%m-%d %H:%M")
        except ValueError:
            errors["end_time"] = "Invalid end time format."
            return errors
        
        if timezone.is_naive(start_time_value):
            start_time_value = timezone.make_aware(
                start_time_value, timezone.get_current_timezone()
            )

        if timezone.is_naive(end_time_value):
            end_time_value = timezone.make_aware(
                end_time_value, timezone.get_current_timezone()
            )
        try:
            capacity_value = int(post_data["capacity"])
        except ValueError:
            errors["capacity"] = "Capacity must be a number."
            return errors
        now = timezone.now()
        if start_time_value < now:
            errors["start_time"] = "Start time must be in the future or now."
            return errors
        if start_time_value >= end_time_value:
            errors["end_time"] = "End time must be after start time."
            return errors
        if capacity_value <= 0:
            errors["capacity"] = "Capacity must be greater than zero."
            return errors
        if post_data["class_type"] not in ["group", "one_on_one"]:
            errors["class_type"] = "Class type must be group or one_on_one."
            return errors
        return errors

    def validate_trainer_cancel(self, trainer, gym_class):
        errors = {}
        now = timezone.now()
        if gym_class.trainer != trainer:
            errors["trainer"] = "You are not allowed to cancel this class."
        if gym_class.start_time <= now:
            errors["start_time"] = "You cannot cancel a class that has already started."
        if getattr(gym_class, "status", "scheduled") == "cancelled":
            errors["status"] = "This class is already cancelled."
        return errors

    def validate_update(self, trainer, gym_class, post_data):
        errors = self.validate_create(trainer, post_data)
        if errors:
            return errors

        try:
            new_capacity = int(post_data.get("capacity", 0))
        except ValueError:
            errors["capacity"] = "Capacity must be a number."
            return errors

        booked_count = ClassBooking.objects.filter(
            gym_class=gym_class,
            status="booked",
        ).count()

        if new_capacity < booked_count:
            errors["capacity"] = (
                f"Capacity cannot be less than the number of booked clients ({booked_count})."
            )

        return errors

class ClassBookingManager(models.Manager):
    def validate_booking(self, user, gym_class):
        errors = {}
        now = timezone.now()
        status = getattr(gym_class, "status", "scheduled")
        if status == "cancelled":
            errors["status"] = "You cannot book this class because it was cancelled."
            return errors
        if gym_class.start_time <= now:
            errors["time"] = "You cannot book a class that already started or finished."
            return errors
        membership = get_user_active_membership(user)
        if membership is None:
            errors["membership"] = "You need an active membership to book a class."
            return errors
        if membership.plan.plan_type == "sessions":
            if membership.remaining_sessions is None or membership.remaining_sessions <= 0:
                errors["sessions"] = "You do not have enough sessions remaining."
                return errors
        existing_booking = self.filter(
            user=user,
            gym_class=gym_class,
            status__in=["booked", "pending"],
        )
        if existing_booking.exists():
            errors["booking"] = "You have already booked this class."
            return errors
        booked_count = self.filter(
            gym_class=gym_class,
            status="booked",
        ).count()
        if booked_count >= gym_class.capacity:
            errors["capacity"] = "This class is fully booked."
            return errors
        return errors

    def validate_user_cancel(self, user, gym_class):
        errors = {}
        booking = self.filter(user=user, gym_class=gym_class).first()
        if booking is None:
            errors["not_found"] = "You do not have a booking for this class."
            return errors
        now = timezone.now()
        if gym_class.start_time <= now:
            errors["start_time"] = "You cannot cancel a class that has already started."
        return errors



class AttendanceManager(models.Manager):
    def validate_attendance_submission(self, trainer, gym_class):
        errors = {}
        if gym_class.trainer != trainer:
            errors["trainer"] = "You are not allowed to take attendance for this class."
            return errors
        now = timezone.now()
        if now < gym_class.start_time:
            errors["time"] = "You can only take attendance at or after the class start time."
            return errors
        return errors
    
class MembershipPlanManager(models.Manager):
    def validate_create(self, post_data):
        errors = {}
        if "name" not in post_data or not post_data["name"]:
            errors["name"] = "Name is required."
            return errors
        if "plan_type" not in post_data or not post_data["plan_type"]:
            errors["plan_type"] = "Plan type is required."
            return errors
        plan_type = post_data["plan_type"]
        if plan_type not in ["time", "sessions"]:
            errors["plan_type"] = "Plan type must be time or sessions."
            return errors
        if "price" not in post_data or not post_data["price"]:
            errors["price"] = "Price is required."
            return errors
        try:
            price_value = Decimal(post_data["price"])
        except:
            errors["price"] = "Invalid price format."
            return errors
        if price_value <= 0:
            errors["price"] = "Price must be greater than zero."
            return errors
        if plan_type == "time":
            if "duration_days" not in post_data or not post_data["duration_days"]:
                errors["duration_days"] = "Duration in days is required for time-based plans."
                return errors
            try:
                duration_value = int(post_data["duration_days"])
            except ValueError:
                errors["duration_days"] = "Duration days must be a number."
                return errors
            if duration_value <= 0:
                errors["duration_days"] = "Duration days must be greater than zero."
                return errors
        if plan_type == "sessions":
            if "sessions_count" not in post_data or not post_data["sessions_count"]:
                errors["sessions_count"] = "Sessions count is required for sessions-based plans."
                return errors
            try:
                sessions_value = int(post_data["sessions_count"])
            except:
                errors["sessions_count"] = "Sessions count must be a number."
                return errors
            if sessions_value <= 0:
                errors["sessions_count"] = "Sessions count must be greater than zero."
                return errors
        return errors


class User(models.Model):
    full_name = models.CharField(max_length=100)
    email = models.CharField(max_length=100, unique=True)
    password_hash = models.CharField(max_length=255)
    role = models.CharField(max_length=100, default="member")
    phone = models.CharField(max_length=20)
    avatar = models.ImageField(upload_to='avatars/', null=True, blank=True)
    status = models.CharField(max_length=20, default="active")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class MembershipPlan(models.Model):
    name = models.CharField(max_length=50)
    duration_days = models.IntegerField(default=0)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    description = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    plan_type = models.CharField(max_length=45)
    sessions_count = models.IntegerField(null=True, blank=True)
    objects = MembershipPlanManager()




class Membership(models.Model):
    user = models.ForeignKey(User, on_delete=models.DO_NOTHING)
    plan = models.ForeignKey(MembershipPlan, on_delete=models.DO_NOTHING)
    start_date = models.DateTimeField()
    end_date = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=45)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    remaining_sessions = models.IntegerField(null=True, blank=True)
    objects = MembershipManager()


class Trainer(models.Model):
    user = models.ForeignKey(User, on_delete=models.DO_NOTHING)
    specialization = models.CharField(max_length=100, null=True, blank=True)
    bio = models.TextField(null=True, blank=True)
    status = models.CharField(max_length=45, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class GymClass(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(null=True, blank=True)
    trainer = models.ForeignKey(Trainer, on_delete=models.DO_NOTHING)
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    capacity = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class_type = models.CharField(max_length=45)
    status = models.CharField(max_length=45, default="scheduled")
    objects = GymClassManager()



class ClassBooking(models.Model):
    user = models.ForeignKey(User, on_delete=models.DO_NOTHING)
    gym_class = models.ForeignKey(GymClass, on_delete=models.DO_NOTHING)
    booking_time = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=45, default="booked")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    objects = ClassBookingManager()


class Attendance(models.Model):
    user = models.ForeignKey(User, on_delete=models.DO_NOTHING, default=1)
    gym_class = models.ForeignKey(GymClass, on_delete=models.DO_NOTHING, default=1)
    attendance_time = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=45, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    objects = AttendanceManager()

class TrainerReview(models.Model):
    trainer = models.ForeignKey(Trainer, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    rating = models.PositiveSmallIntegerField(choices=[(i, str(i)) for i in range(1, 6)])
    comment = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('trainer', 'user')
        ordering = ['-created_at']

def register_validator(postData):
    errors = {}
    EMAIL_REGEX = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
    PHONE_REGEX = re.compile(r'^\+?[0-9]{10,15}$')
    today = date.today()

    if not postData.get('full_name') or len(postData['full_name']) < 3:
        errors['full_name'] = "Full name must be at least 3 characters."

    if 'email' in postData:
        if not EMAIL_REGEX.match(postData['email']):
            errors['email'] = "Invalid email format."
        elif User.objects.filter(email=postData['email']).exists():
            errors['email_unique'] = "Email already registered."

    if 'password' in postData and len(postData['password']) < 8:
        errors['password'] = "Password must be at least 8 characters."

    if 'password' in postData and 'confirm_pw' in postData and postData['password'] != postData['confirm_pw']:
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
        phone=postData.get('phone', ''),
        status="active",
    )
    if user.role == 'coach':
        Trainer.objects.create(user=user, specialization='', bio='',status="pending")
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
        bio=postData.get('bio', ''),
        status="pending"
    )
    return trainer

    
def membership_can_modify(membership):
    now = timezone.now()
    if membership.status not in ["pending", "active"]:
        return False
    if now < membership.start_date:
        return True
    if membership.start_date <= now <= membership.start_date + timedelta(hours=24):
        return True
    return False


def create_membership_from_post(user, post_data):
    plan = MembershipPlan.objects.get(id=post_data["plan_id"])
    raw_date = post_data["start_date"]
    if "T" in raw_date:
        start_date_value = datetime.strptime(raw_date, "%Y-%m-%dT%H:%M")
    else:
        start_date_value = datetime.strptime(raw_date, "%Y-%m-%d")
    now = timezone.now()

    if timezone.is_naive(start_date_value):
        start_date_value = timezone.make_aware(
            start_date_value,
            timezone.get_current_timezone()
        )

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
    raw_date = post_data["start_date"]
    if "T" in raw_date:
        start_date_value = datetime.strptime(raw_date, "%Y-%m-%dT%H:%M")
    else:
        start_date_value = datetime.strptime(raw_date, "%Y-%m-%d")
    now = timezone.now()

    if timezone.is_naive(start_date_value):
        start_date_value = timezone.make_aware(
            start_date_value,
            timezone.get_current_timezone()
        )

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
    return MembershipPlan.objects.annotate(
        plan_type_order=Case(
            When(plan_type="time", then=0),
            When(plan_type="sessions", then=1),
            default=2,
            output_field=IntegerField(),
        )
    ).order_by("plan_type_order", "price")


def get_user_memberships(user):
    return Membership.objects.filter(user=user).order_by("-start_date")


def get_membership_for_user(membership_id, user):
    try:
        return Membership.objects.get(id=membership_id, user=user)
    except Membership.DoesNotExist:
        return None

def get_today_classes():
    today = date.today()
    start = datetime.combine(today, time.min)
    end = datetime.combine(today, time.max)
    start = timezone.make_aware(
        datetime.combine(today, time.min),
        timezone.get_current_timezone()
    )
    end = timezone.make_aware(
        datetime.combine(today, time.max),
        timezone.get_current_timezone()
    )
    return GymClass.objects.filter(start_time__range=(start, end))



def get_user_active_membership(user):
    return Membership.objects.filter(user=user, status__in=["pending", "active"]).order_by("-start_date").first()


def get_trainer_classes_for_range(trainer, start, end):
    return GymClass.objects.filter(trainer=trainer, start_time__range=(start, end)).order_by("start_time")


def get_upcoming_classes():
    now = timezone.now()
    return GymClass.objects.filter(start_time__gte=now).order_by("start_time")

def create_class_booking_for_user(user, gym_class):
    membership = get_user_active_membership(user)
    now = timezone.now()
    if membership and membership.plan.plan_type == "sessions":
        if membership.remaining_sessions is not None:
            membership.remaining_sessions -= 1
            membership.save()
    booking = ClassBooking.objects.create(
        user=user,
        gym_class=gym_class,
        booking_time=now,
        status="booked",
    )
    return booking



def get_trainer_for_user(user):
    try:
        return Trainer.objects.get(user=user)
    except Trainer.DoesNotExist:
        return None


def get_gym_class_for_trainer(gym_class_id, trainer):
    try:
        return GymClass.objects.get(id=gym_class_id, trainer=trainer)
    except GymClass.DoesNotExist:
        return None


def get_class_bookings_for_attendance(gym_class):
    return ClassBooking.objects.filter(
        gym_class=gym_class,
        status__in=["booked", "pending"],
    ).select_related("user")


def get_attendance_for_class(gym_class):
    return Attendance.objects.filter(gym_class=gym_class)


def save_class_attendance(gym_class, attendance_dict):
    now = timezone.now()
    for user_id, status in attendance_dict.items():
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            continue
        existing = Attendance.objects.filter(user=user, gym_class=gym_class).first()
        if existing:
            existing.status = status
            existing.attendance_time = now
            existing.save()
        else:
            Attendance.objects.create(
                user=user,
                gym_class=gym_class,
                attendance_time=now,
                status=status,
            )



def get_membership_plan_by_id(plan_id):
    try:
        return MembershipPlan.objects.get(id=plan_id)
    except MembershipPlan.DoesNotExist:
        return None


def create_gym_class_from_post(trainer, post_data):
    name = post_data.get("name", "").strip()
    description = post_data.get("description", "").strip()
    start_str = post_data.get("start_time")
    end_str = post_data.get("end_time")
    capacity = int(post_data.get("capacity") or 0)
    class_type = post_data.get("class_type", "").strip()

    start_naive = datetime.strptime(start_str, "%Y-%m-%dT%H:%M")
    end_naive = datetime.strptime(end_str, "%Y-%m-%dT%H:%M")

    start_local = LOCAL_TZ.localize(start_naive)
    end_local = LOCAL_TZ.localize(end_naive)

    start_utc = start_local.astimezone(dt_timezone.utc)
    end_utc = end_local.astimezone(dt_timezone.utc)


    return GymClass.objects.create(
        trainer=trainer,
        name=name,
        description=description,
        start_time=start_utc,
        end_time=end_utc,
        capacity=capacity,
        class_type=class_type,
    )

def get_gym_class_by_id(gym_class_id):
    try:
        return GymClass.objects.get(id=gym_class_id)
    except GymClass.DoesNotExist:
        return None





def create_membership_plan_from_post(post_data):
    name = post_data["name"]
    plan_type = post_data["plan_type"]
    description = post_data.get("description") or ""
    price = Decimal(post_data["price"])
    duration_days = 0
    sessions_count = None
    if plan_type == "time":
        duration_days = int(post_data["duration_days"])
    if plan_type == "sessions":
        sessions_count = int(post_data["sessions_count"])
    return MembershipPlan.objects.create(
        name=name,
        duration_days=duration_days,
        price=price,
        description=description,
        plan_type=plan_type,
        sessions_count=sessions_count,
    )

def get_user_dashboard_data(user):
    now = timezone.now()
    membership = get_user_active_membership(user)
    today_classes = get_today_classes()
    upcoming_bookings = ClassBooking.objects.filter(
        user=user,
        status="booked",
        gym_class__start_time__gte=now,
    ).select_related("gym_class").order_by("gym_class__start_time")[:3]
    visits_this_month = Attendance.objects.filter(
        user=user,
        attendance_time__year=now.year,
        attendance_time__month=now.month,
        status="present",
    ).count()
    visits_limit = None
    if membership and membership.plan.plan_type == "sessions" and membership.plan.sessions_count:
        visits_limit = membership.plan.sessions_count
    total_booked = ClassBooking.objects.filter(user=user, status="booked").count()
    attendance_rate = None
    if total_booked > 0:
        total_present = Attendance.objects.filter(user=user, status="present").count()
        attendance_rate = int(round((total_present * 100) / total_booked))
    return {
        "active_membership": membership,
        "today_classes": today_classes,
        "upcoming_bookings": upcoming_bookings,
        "visits_this_month": visits_this_month,
        "visits_limit": visits_limit,
        "attendance_rate": attendance_rate,
    }


def get_weekly_schedule_data(current_user, reference_date=None):
    if reference_date is None:
        reference_date = date.today()

    week_start = reference_date - timedelta(days=reference_date.weekday())

    start_dt = datetime.combine(week_start, time.min)
    start_dt = timezone.make_aware(start_dt, timezone.get_current_timezone())
    end_dt = start_dt + timedelta(days=7)

    classes_qs = GymClass.objects.filter(
        start_time__gte=start_dt,
        start_time__lt=end_dt
    ).select_related("trainer")

    bookings_qs = ClassBooking.objects.filter(
        user=current_user,
        gym_class__in=classes_qs
    )

    booked_class_ids = set(b.gym_class_id for b in bookings_qs)

    schedule = {
        "monday": [],
        "tuesday": [],
        "wednesday": [],
        "thursday": [],
        "friday": [],
        "saturday": [],
        "sunday": [],
    }

    day_map = [
        "monday",
        "tuesday",
        "wednesday",
        "thursday",
        "friday",
        "saturday",
        "sunday",
    ]

    now = timezone.now()

    for cls in classes_qs:
        local_start = cls.start_time.astimezone(timezone.get_current_timezone())
        weekday_index = local_start.weekday()
        day_key = day_map[weekday_index]

        spots_left = cls.capacity - cls.classbooking_set.count()
        is_full = spots_left <= 0
        has_started = cls.start_time <= now
        is_booked = cls.id in booked_class_ids
        status = getattr(cls, "status", "scheduled")
        is_cancelled = status == "cancelled"

        schedule[day_key].append(
            {
                "id": cls.id,
                "name": cls.name,
                "class_type": cls.class_type,
                "trainer_name": cls.trainer.user.full_name if hasattr(cls.trainer, "user") else cls.trainer.name,
                "start_time": cls.start_time,
                "end_time": cls.end_time,
                "spots_left": spots_left,
                "is_full": is_full,
                "has_started": has_started,
                "is_booked": is_booked,
                "status": status,
                "is_cancelled": is_cancelled,
            }
        )

    for key in schedule.keys():
        schedule[key].sort(key=lambda x: x["start_time"])

    return schedule, week_start



def cancel_class(gym_class):
    gym_class.status = "cancelled"
    gym_class.save()
    return gym_class


def cancel_booking_for_user(user, gym_class):
    booking = ClassBooking.objects.filter(user=user, gym_class=gym_class).first()
    if booking is None:
        return None

    membership = get_user_active_membership(user)
    if membership and membership.plan.plan_type == "sessions" and membership.remaining_sessions is not None:
        membership.remaining_sessions += 1
        membership.save()

    booking.delete()
    return booking


def update_gym_class_from_post(gym_class, post_data):
    name = post_data.get("name", "").strip()
    description = post_data.get("description", "").strip()
    start_str = post_data.get("start_time")
    end_str = post_data.get("end_time")
    capacity = int(post_data.get("capacity") or 0)
    class_type = post_data.get("class_type", "").strip()

    start_naive = datetime.strptime(start_str, "%Y-%m-%dT%H:%M")
    end_naive = datetime.strptime(end_str, "%Y-%m-%dT%H:%M")

    start_local = LOCAL_TZ.localize(start_naive)
    end_local = LOCAL_TZ.localize(end_naive)


    start_utc = start_local.astimezone(dt_timezone.utc)
    end_utc = end_local.astimezone(dt_timezone.utc)


    gym_class.name = name
    gym_class.description = description
    gym_class.start_time = start_utc
    gym_class.end_time = end_utc
    gym_class.capacity = capacity
    gym_class.class_type = class_type
    gym_class.save()
    return gym_class


def get_admin_dashboard_data():
    now = timezone.now()
    today = now.date()
    seven_days = today + timedelta(days=7)

    active_clients_qs = Membership.objects.filter(
        user__role="client",
        user__status="active",
        status__in=["pending", "active"],
    ).values("user").distinct()
    active_clients_count = active_clients_qs.count()

    active_coaches_count = Trainer.objects.filter(
        status="active",
        user__status="active",
    ).count()

    new_members_qs = Membership.objects.filter(
        created_at__year=today.year,
        created_at__month=today.month
    ).values("user").distinct()
    new_members_count = new_members_qs.count()

    monthly_revenue_value = Membership.objects.filter(
        created_at__year=today.year,
        created_at__month=today.month
    ).aggregate(total=Sum("plan__price"))["total"]
    if monthly_revenue_value is None:
        monthly_revenue_value = Decimal("0.00")

    bookings_today = ClassBooking.objects.filter(
        status="booked",
        gym_class__start_time__date=today
    ).count()

    classes_today = GymClass.objects.filter(
        start_time__date=today
    ).count()

    active_memberships_qs = Membership.objects.filter(
        status__in=["pending", "active"]
    ).select_related("plan")

    total_active_memberships = active_memberships_qs.count()
    plan_counts = {}
    for m in active_memberships_qs:
        if m.plan is None:
            continue
        plan_name = m.plan.name
        if plan_name in plan_counts:
            plan_counts[plan_name] += 1
        else:
            plan_counts[plan_name] = 1

    plan_stats = []
    for name, count in plan_counts.items():
        if total_active_memberships > 0:
            percentage = int(round((count * 100.0) / float(total_active_memberships)))
        else:
            percentage = 0
        plan_stats.append(
            {
                "plan_name": name,
                "count": count,
                "percentage": percentage,
            }
        )

    ending_qs = Membership.objects.filter(
        status="active",
        end_date__isnull=False,
        end_date__date__gte=today,
        end_date__date__lte=seven_days,
    ).select_related("user", "plan")

    memberships_ending_soon = []
    for m in ending_qs:
        expiry_date = m.end_date.date()
        days_left = (expiry_date - today).days
        memberships_ending_soon.append(
            {
                "client_name": m.user.full_name,
                "plan_name": m.plan.name if m.plan else "",
                "expiry_date": m.end_date,
                "days_left": days_left,
            }
        )

    return {
        "active_clients_count": active_clients_count,
        "active_coaches_count": active_coaches_count,
        "new_members_count": new_members_count,
        "monthly_revenue": monthly_revenue_value,
        "bookings_today": bookings_today,
        "classes_today": classes_today,
        "plan_stats": plan_stats,
        "memberships_ending_soon": memberships_ending_soon,
    }


def get_admin_coaches_list():
    return Trainer.objects.select_related("user").annotate(
        status_order=Case(
            When(status="pending", then=0),
            When(status="active", then=1),
            When(status="inactive", then=2),
            default=3,
            output_field=IntegerField(),
        )
    ).order_by("status_order", "-created_at")


def get_admin_clients_list():
    clients_qs = User.objects.filter(role="client").order_by("id")
    clients = []
    for u in clients_qs:
        membership = get_latest_membership_for_user(u)
        if membership and membership.plan:
            plan_name = membership.plan.name
            plan_id = membership.plan.id
            membership_status = membership.status
        elif membership:
            plan_name = None
            plan_id = None
            membership_status = membership.status
        else:
            plan_name = None
            plan_id = None
            membership_status = "no_membership"
        clients.append(
            {
                "id": u.id,
                "full_name": u.full_name,
                "email": u.email,
                "phone": u.phone,
                "plan_name": plan_name,
                "plan_id": plan_id,
                "membership_status": membership_status,
                "client_status": u.status,
            }
        )
    return clients


def validate_admin_client_post(post_data, user_instance=None):
    errors = {}

    full_name = (post_data.get("full_name") or "").strip()
    email = (post_data.get("email") or "").strip().lower()
    phone = (post_data.get("phone") or "").strip()
    plan_id = post_data.get("plan_id") or ""
    membership_status = post_data.get("membership_status") or ""
    client_status = (post_data.get("client_status") or "").strip()
    start_date_raw = (post_data.get("start_date") or "").strip()

    if not full_name:
        errors["full_name"] = "Full name is required."

    if not email:
        errors["email"] = "Email is required."
    else:
        qs = User.objects.filter(email=email)
        if user_instance is not None:
            qs = qs.exclude(id=user_instance.id)
        if qs.exists():
            errors["email"] = "Email is already in use."

    if not phone:
        errors["phone"] = "Phone is required."

    if client_status and client_status not in ["active", "inactive"]:
        errors["client_status"] = "Invalid client status."

    if membership_status and membership_status not in ["cancelled", "no_membership"]:
        errors["membership_status"] = "Invalid membership status."


    if plan_id:
        try:
            int(plan_id)
        except ValueError:
            errors["plan_id"] = "Invalid membership plan."
            return errors
        if not MembershipPlan.objects.filter(id=plan_id).exists():
            errors["plan_id"] = "Selected membership plan does not exist."
        if not start_date_raw:
            errors["start_date"] = "Start date is required when a membership plan is selected."
        else:
            try:
                if "T" in start_date_raw:
                    datetime.strptime(start_date_raw, "%Y-%m-%dT%H:%M")
                else:
                    datetime.strptime(start_date_raw, "%Y-%m-%d")
            except ValueError:
                errors["start_date"] = "Invalid start date format."
    else:
        if start_date_raw:
            errors["start_date"] = "Start date cannot be set without a membership plan."

    return errors

def create_admin_client_from_post(post_data):
    full_name = (post_data.get("full_name") or "").strip()
    email = (post_data.get("email") or "").strip().lower()
    phone = (post_data.get("phone") or "").strip()
    plan_id = post_data.get("plan_id") or ""
    membership_status = post_data.get("membership_status") or ""
    client_status = (post_data.get("client_status") or "").strip() or "active"

    if client_status not in ["active", "inactive"]:
        client_status = "active"

    raw_password = post_data.get("password")
    if not raw_password:
        raw_password = get_random_string(16)

    password_hash = make_password(raw_password)

    user = User.objects.create(
        full_name=full_name,
        email=email,
        password_hash=password_hash,
        role="client",
        phone=phone,
        status=client_status,
    )

    if plan_id:
        plan = MembershipPlan.objects.get(id=plan_id)
        start_raw = (post_data.get("start_date") or "").strip()
        now = timezone.now()
        if start_raw:
            if "T" in start_raw:
                start_date = datetime.strptime(start_raw, "%Y-%m-%dT%H:%M")
            else:
                start_date = datetime.strptime(start_raw, "%Y-%m-%d")
            if timezone.is_naive(start_date):
                start_date = timezone.make_aware(start_date, timezone.get_current_timezone())
        else:
            start_date = now

        if membership_status == "cancelled":
            status = "cancelled"
        else:
            status = "pending" if start_date > now else "active"

        end_date_value = None
        remaining_sessions_value = None
        if plan.plan_type == "time":
            if plan.duration_days is not None:
                end_date_value = start_date + timedelta(days=plan.duration_days)
        if plan.plan_type == "sessions":
            if plan.sessions_count is not None:
                remaining_sessions_value = plan.sessions_count

        Membership.objects.create(
            user=user,
            plan=plan,
            start_date=start_date,
            end_date=end_date_value,
            status=status,
            remaining_sessions=remaining_sessions_value,
        )

    return user


def update_admin_client_from_post(user, post_data):
    full_name = (post_data.get("full_name") or "").strip()
    email = (post_data.get("email") or "").strip().lower()
    phone = (post_data.get("phone") or "").strip()
    plan_id = post_data.get("plan_id") or ""
    membership_status = post_data.get("membership_status") or ""
    client_status = (post_data.get("client_status") or "").strip()
    start_raw = (post_data.get("start_date") or "").strip()

    if full_name:
        user.full_name = full_name
    if email:
        user.email = email
    user.phone = phone
    if client_status in ["active", "inactive"]:
        user.status = client_status
    user.save()

    membership = Membership.objects.filter(user=user).order_by("-start_date").first()
    now = timezone.now()

    if not plan_id and not membership_status and not start_raw:
        return user

    if plan_id:
        plan = MembershipPlan.objects.get(id=plan_id)
        if start_raw:
            if "T" in start_raw:
                start_date = datetime.strptime(start_raw, "%Y-%m-%dT%H:%M")
            else:
                start_date = datetime.strptime(start_raw, "%Y-%m-%d")
            if timezone.is_naive(start_date):
                start_date = timezone.make_aware(start_date, timezone.get_current_timezone())
        else:
            start_date = now

        if membership is None:
            membership = Membership(user=user, plan=plan)
        else:
            membership.plan = plan

        membership.start_date = start_date

        if membership_status == "cancelled":
            status = "cancelled"
        else:
            status = "pending" if start_date > now else "active"

        membership.status = status

        end_date_value = None
        remaining_sessions_value = None
        if plan.plan_type == "time":
            if plan.duration_days is not None:
                end_date_value = start_date + timedelta(days=plan.duration_days)
        if plan.plan_type == "sessions":
            if plan.sessions_count is not None:
                remaining_sessions_value = plan.sessions_count

        membership.end_date = end_date_value
        membership.remaining_sessions = remaining_sessions_value
        membership.save()
    else:
        if membership and membership_status == "cancelled":
            membership.status = "cancelled"
            membership.save()

    return user


def get_trainer_by_id(trainer_id):
    try:
        return Trainer.objects.select_related("user").get(id=trainer_id)
    except Trainer.DoesNotExist:
        return None


def validate_admin_coach_post(post_data, trainer=None):
    errors = {}

    full_name = (post_data.get("full_name") or "").strip()
    email = (post_data.get("email") or "").strip().lower()
    phone = (post_data.get("phone") or "").strip()
    status_value = (post_data.get("status") or "").strip() or "pending"

    if not full_name:
        errors["full_name"] = "Full name is required."

    if not email:
        errors["email"] = "Email is required."
    else:
        qs = User.objects.filter(email=email)
        if trainer is not None and trainer.user_id:
            qs = qs.exclude(id=trainer.user_id)
        if qs.exists():
            errors["email"] = "Email is already in use."

    if not phone:
        errors["phone"] = "Phone is required."

    if status_value not in ["pending", "active", "inactive"]:
        errors["status"] = "Invalid status."

    return errors



def create_admin_coach_from_post(post_data):
    full_name = (post_data.get("full_name") or "").strip()
    email = (post_data.get("email") or "").strip().lower()
    phone = (post_data.get("phone") or "").strip()
    specialization = (post_data.get("specialization") or "").strip()
    bio = (post_data.get("bio") or "").strip()
    status_value = (post_data.get("status") or "").strip() or "active"

    if status_value not in ["pending", "active", "inactive"]:
        status_value = "active"

    raw_password = post_data.get("password")
    if not raw_password:
        raw_password = get_random_string(16)

    password_hash = make_password(raw_password)

    user = User.objects.create(
        full_name=full_name,
        email=email,
        password_hash=password_hash,
        role="coach",
        phone=phone
    )

    trainer = Trainer.objects.create(
        user=user,
        specialization=specialization,
        bio=bio,
        status=status_value
    )

    return trainer

def update_admin_coach_from_post(trainer, post_data):
    full_name = (post_data.get("full_name") or "").strip()
    email = (post_data.get("email") or "").strip().lower()
    phone = (post_data.get("phone") or "").strip()
    specialization = (post_data.get("specialization") or "").strip()
    bio = (post_data.get("bio") or "").strip()
    status_value = (post_data.get("status") or "").strip() or trainer.status

    if status_value not in ["pending", "active", "inactive"]:
        status_value = trainer.status

    user = trainer.user
    if full_name:
        user.full_name = full_name
    if email:
        user.email = email
    user.phone = phone
    user.save()

    trainer.specialization = specialization
    trainer.bio = bio
    trainer.status = status_value
    trainer.save()

    return trainer

def get_client_by_id(client_id):
    try:
        return User.objects.get(id=client_id, role="client")
    except User.DoesNotExist:
        return None
    
def get_latest_membership_for_user(user):
    return Membership.objects.filter(user=user).order_by("-start_date").first()


def get_booking_by_id(booking_id):
    try:
        return ClassBooking.objects.select_related("user", "gym_class").get(id=booking_id)
    except ClassBooking.DoesNotExist:
        return None


def validate_admin_booking_cancel(booking):
    errors = {}
    if booking is None:
        errors["not_found"] = "Booking not found."
        return errors
    gym_class = booking.gym_class
    now = timezone.now()
    if gym_class.start_time <= now:
        errors["start_time"] = "You cannot cancel a booking for a class that has already started."
    return errors


def validate_admin_cancel_class(gym_class):
    errors = {}
    if gym_class is None:
        errors["not_found"] = "Class not found."
        return errors
    now = timezone.now()
    if gym_class.start_time <= now:
        errors["start_time"] = "You cannot cancel a class that has already started."
    if gym_class.status == "cancelled":
        errors["status"] = "This class is already cancelled."
    return errors



def get_admin_bookings_data():
    classes_qs = GymClass.objects.select_related("trainer__user").order_by("-start_time")
    bookings_qs = ClassBooking.objects.filter(gym_class__in=classes_qs).select_related("user")

    bookings_by_class = {}
    for b in bookings_qs:
        class_id = b.gym_class_id
        if class_id not in bookings_by_class:
            bookings_by_class[class_id] = []
        bookings_by_class[class_id].append(b)

    for key in bookings_by_class.keys():
        bookings_by_class[key].sort(key=lambda b: b.booking_time)

    now = timezone.now()
    classes_list = []
    for cls in classes_qs:
        class_bookings = bookings_by_class.get(cls.id, [])
        booked_count = 0
        for b in class_bookings:
            if b.status in ["booked", "pending"]:
                booked_count += 1
        spots_left = cls.capacity - booked_count
        status = cls.status
        has_started = cls.start_time <= now
        is_cancelled = status == "cancelled"
        trainer_name = ""
        if hasattr(cls.trainer, "user"):
            trainer_name = cls.trainer.user.full_name

        classes_list.append(
            {
                "id": cls.id,
                "name": cls.name,
                "trainer_name": trainer_name,
                "start_time": cls.start_time,
                "end_time": cls.end_time,
                "capacity": cls.capacity,
                "booked_count": booked_count,
                "spots_left": spots_left,
                "status": status,
                "has_started": has_started,
                "is_cancelled": is_cancelled,
                "bookings": class_bookings,
            }
        )

    return classes_list



def validate_admin_membership_plan_post(post_data, plan_instance=None):
    return MembershipPlan.objects.validate_create(post_data)


def create_admin_membership_plan_from_post(post_data):
    return create_membership_plan_from_post(post_data)


def update_admin_membership_plan_from_post(plan, post_data):
    name = (post_data.get("name") or "").strip()
    plan_type = (post_data.get("plan_type") or "").strip()
    description = (post_data.get("description") or "").strip()
    price_raw = (post_data.get("price") or "").strip()
    price = Decimal(price_raw)

    duration_days = 0
    sessions_count = None

    if plan_type == "time":
        duration_raw = post_data.get("duration_days") or "0"
        duration_days = int(duration_raw)
        sessions_count = None

    if plan_type == "sessions":
        sessions_raw = post_data.get("sessions_count") or "0"
        sessions_count = int(sessions_raw)
        duration_days = 0

    plan.name = name
    plan.plan_type = plan_type
    plan.description = description
    plan.price = price
    plan.duration_days = duration_days
    plan.sessions_count = sessions_count
    plan.save()
    return plan



def get_admin_revenue_data():
    now = timezone.now()
    today = now.date()
    thirty_days_ago = today - timedelta(days=30)

    total_revenue = Membership.objects.aggregate(
        total=Sum("plan__price")
    )["total"] or Decimal("0.00")

    revenue_this_year = Membership.objects.filter(
        created_at__year=today.year
    ).aggregate(
        total=Sum("plan__price")
    )["total"] or Decimal("0.00")

    revenue_this_month = Membership.objects.filter(
        created_at__year=today.year,
        created_at__month=today.month
    ).aggregate(
        total=Sum("plan__price")
    )["total"] or Decimal("0.00")

    revenue_last_30_days = Membership.objects.filter(
        created_at__date__gte=thirty_days_ago,
        created_at__date__lte=today
    ).aggregate(
        total=Sum("plan__price")
    )["total"] or Decimal("0.00")

    total_memberships = Membership.objects.count()

    plan_revenue_qs = Membership.objects.filter(
        plan__isnull=False
    ).values(
        "plan__name"
    ).annotate(
        total_revenue=Sum("plan__price"),
        memberships_count=Count("id"),
    ).order_by("-total_revenue")

    revenue_by_plan = []
    for row in plan_revenue_qs:
        revenue_by_plan.append(
            {
                "plan_name": row["plan__name"],
                "total_revenue": row["total_revenue"] or Decimal("0.00"),
                "memberships_count": row["memberships_count"],
            }
        )

    return {
        "total_revenue": total_revenue,
        "revenue_this_year": revenue_this_year,
        "revenue_this_month": revenue_this_month,
        "revenue_last_30_days": revenue_last_30_days,
        "total_memberships": total_memberships,
        "revenue_by_plan": revenue_by_plan,
    }


def get_client_dashboard_data(user):
    now = timezone.now()
    membership = get_user_active_membership(user)
    today_classes = get_today_classes()
    upcoming_bookings = ClassBooking.objects.filter(
        user=user,
        status="booked",
        gym_class__start_time__gte=now,
    ).select_related("gym_class").order_by("gym_class__start_time")[:3]
    visits_this_month = Attendance.objects.filter(
        user=user,
        attendance_time__year=now.year,
        attendance_time__month=now.month,
        status="present",
    ).count()
    visits_limit = None
    if membership and membership.plan.plan_type == "sessions" and membership.plan.sessions_count:
        visits_limit = membership.plan.sessions_count
    total_booked = ClassBooking.objects.filter(user=user, status="booked").count()
    attendance_rate = None
    if total_booked > 0:
        total_present = Attendance.objects.filter(user=user, status="present").count()
        attendance_rate = int(round((total_present * 100) / total_booked))
    return {
        "active_membership": membership,
        "today_classes": today_classes,
        "upcoming_bookings": upcoming_bookings,
        "visits_this_month": visits_this_month,
        "visits_limit": visits_limit,
        "attendance_rate": attendance_rate,
    }



def get_coach_dashboard_data(user):
    trainer = get_trainer_for_user(user)
    if trainer is None:
        return {
            "trainer": None,
            "today_trainer_classes": [],
            "upcoming_trainer_classes": [],
            "trainer_total_classes_this_month": 0,
            "trainer_total_unique_clients_this_month": 0,
        }

    now = timezone.now()
    today = now.date()

    start_today = datetime.combine(today, time.min)
    start_today = timezone.make_aware(start_today, timezone.get_current_timezone())
    end_today = start_today + timedelta(days=1)

    today_trainer_classes = GymClass.objects.filter(
        trainer=trainer,
        start_time__gte=start_today,
        start_time__lt=end_today,
    ).order_by("start_time")

    upcoming_trainer_classes = GymClass.objects.filter(
        trainer=trainer,
        start_time__gte=now,
    ).order_by("start_time")[:5]

    classes_this_month_qs = GymClass.objects.filter(
        trainer=trainer,
        start_time__year=today.year,
        start_time__month=today.month,
    )
    trainer_total_classes_this_month = classes_this_month_qs.count()

    trainer_total_unique_clients_this_month = Attendance.objects.filter(
        gym_class__trainer=trainer,
        attendance_time__year=today.year,
        attendance_time__month=today.month,
        status="present",
    ).values("user_id").distinct().count()

    return {
        "trainer": trainer,
        "today_trainer_classes": today_trainer_classes,
        "upcoming_trainer_classes": upcoming_trainer_classes,
        "trainer_total_classes_this_month": trainer_total_classes_this_month,
        "trainer_total_unique_clients_this_month": trainer_total_unique_clients_this_month,
    }
