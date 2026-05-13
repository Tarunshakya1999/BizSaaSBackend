from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta


# ─── SAAS SUBSCRIPTION (tumhara apna plan jo users lete hain) ───────────────

class SaaSPlan(models.Model):
    """Tumhare SaaS ke plans — Monthly aur Yearly"""
    PLAN_CHOICES = [
        ('monthly', 'Monthly'),
        ('yearly', 'Yearly'),
    ]
    name = models.CharField(max_length=100)
    plan_type = models.CharField(max_length=20, choices=PLAN_CHOICES)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    duration_days = models.IntegerField()  # 30 or 365
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} - ₹{self.price}"


class UserSaaSSubscription(models.Model):
    """Har user ka SaaS subscription status"""
    STATUS_CHOICES = [
        ('trial', 'Free Trial'),
        ('active', 'Active'),
        ('expired', 'Expired'),
        ('suspended', 'Suspended'),  # Admin ne manually band kiya
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='saas_subscription')
    plan = models.ForeignKey(SaaSPlan, on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='trial')
    trial_start = models.DateTimeField(auto_now_add=True)
    trial_end = models.DateTimeField(null=True, blank=True)
    subscription_start = models.DateField(null=True, blank=True)
    subscription_end = models.DateField(null=True, blank=True)
    payment_screenshot = models.ImageField(upload_to='payments/', null=True, blank=True)
    admin_notes = models.TextField(blank=True)  # Admin ke notes
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        # Naya user — trial set karo
        if not self.pk and not self.trial_end:
            self.trial_end = timezone.now() + timedelta(days=15)
        super().save(*args, **kwargs)

    @property
    def is_access_allowed(self):
        """Kya user software use kar sakta hai?"""
        today = timezone.now()
        if self.status == 'suspended':
            return False
        if self.status == 'active' and self.subscription_end:
            return self.subscription_end >= today.date()
        if self.status == 'trial':
            return self.trial_end >= today if self.trial_end else False
        return False

    @property
    def trial_days_remaining(self):
        if self.status == 'trial' and self.trial_end:
            delta = self.trial_end - timezone.now()
            return max(0, delta.days)
        return 0

    @property
    def subscription_days_remaining(self):
        if self.status == 'active' and self.subscription_end:
            delta = self.subscription_end - timezone.now().date()
            return max(0, delta.days)
        return 0

    def __str__(self):
        return f"{self.user.username} - {self.status}"


# ─── BUSINESS ───────────────────────────────────────────────────────────────

class Business(models.Model):
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='businesses')
    name = models.CharField(max_length=200)
    type = models.CharField(max_length=100, choices=[
        ('gym', 'Gym'),
        ('salon', 'Salon'),
        ('coaching', 'Coaching Center'),
        ('pg', 'PG/Hostel'),
        ('tiffin', 'Tiffin Service'),
        ('other', 'Other'),
    ], default='other')
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=15, blank=True)
    upi_id = models.CharField(max_length=100, blank=True)  # Business owner ki UPI ID
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


# ─── PLAN (Business ke andar ke plans) ──────────────────────────────────────

class Plan(models.Model):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name='plans')
    name = models.CharField(max_length=100)
    duration_days = models.IntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.name} - {self.business.name}"


# ─── CUSTOMER ───────────────────────────────────────────────────────────────

class Customer(models.Model):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name='customers')
    name = models.CharField(max_length=200)
    phone = models.CharField(max_length=15)  # WhatsApp reminder ke liye zaroori
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} - {self.business.name}"


# ─── SUBSCRIPTION ────────────────────────────────────────────────────────────

class Subscription(models.Model):
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('expired', 'Expired'),
        ('paused', 'Paused'),
    ]
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='subscriptions')
    plan = models.ForeignKey(Plan, on_delete=models.SET_NULL, null=True)
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        today = timezone.now().date()
        if self.end_date < today:
            self.status = 'expired'
        elif self.status != 'paused':
            self.status = 'active'
        super().save(*args, **kwargs)

    @property
    def days_remaining(self):
        today = timezone.now().date()
        delta = self.end_date - today
        return delta.days

    def __str__(self):
        return f"{self.customer.name} - {self.plan.name if self.plan else 'No Plan'}"


# ─── PAYMENT ─────────────────────────────────────────────────────────────────

class Payment(models.Model):
    STATUS_CHOICES = [
        ('paid', 'Paid'),
        ('unpaid', 'Unpaid'),
        ('partial', 'Partial'),
    ]
    subscription = models.ForeignKey(Subscription, on_delete=models.CASCADE, related_name='payments')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='unpaid')
    payment_date = models.DateField(null=True, blank=True)
    due_date = models.DateField()
    method = models.CharField(max_length=50, choices=[
        ('cash', 'Cash'),
        ('upi', 'UPI'),
        ('bank', 'Bank Transfer'),
        ('card', 'Card'),
    ], default='cash')
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.subscription.customer.name} - ₹{self.amount} - {self.status}"