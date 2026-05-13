from django.contrib import admin
from django.utils import timezone
from datetime import timedelta, date
from .models import (
    SaaSPlan, UserSaaSSubscription, Business, Plan,
    Customer, Subscription, Payment
)


# ─── SAAS PLANS ──────────────────────────────────────────────────────────────

@admin.register(SaaSPlan)
class SaaSPlanAdmin(admin.ModelAdmin):
    list_display = ['name', 'plan_type', 'price', 'duration_days', 'is_active']
    list_editable = ['is_active']


# ─── USER SAAS SUBSCRIPTIONS ─────────────────────────────────────────────────

@admin.register(UserSaaSSubscription)
class UserSaaSSubscriptionAdmin(admin.ModelAdmin):
    list_display = [
        'user', 'status', 'plan', 'trial_end_display',
        'subscription_end', 'access_status', 'created_at'
    ]
    list_filter = ['status']
    search_fields = ['user__username', 'user__email']
    list_editable = ['status']
    readonly_fields = ['trial_start', 'created_at', 'updated_at']
    
    actions = [
        'activate_monthly', 'activate_yearly',
        'suspend_user', 'reset_to_trial'
    ]

    def trial_end_display(self, obj):
        if obj.trial_end:
            return obj.trial_end.strftime('%d %b %Y')
        return '-'
    trial_end_display.short_description = 'Trial Ends'

    def access_status(self, obj):
        return '✅ Allowed' if obj.is_access_allowed else '🚫 Blocked'
    access_status.short_description = 'Access'

    def activate_monthly(self, request, queryset):
        monthly = SaaSPlan.objects.filter(plan_type='monthly', is_active=True).first()
        for sub in queryset:
            sub.status = 'active'
            sub.plan = monthly
            sub.subscription_start = date.today()
            sub.subscription_end = date.today() + timedelta(days=30)
            sub.save()
        self.message_user(request, f'{queryset.count()} users ko Monthly plan activate kiya gaya.')
    activate_monthly.short_description = '✅ Monthly Plan Activate Karo'

    def activate_yearly(self, request, queryset):
        yearly = SaaSPlan.objects.filter(plan_type='yearly', is_active=True).first()
        for sub in queryset:
            sub.status = 'active'
            sub.plan = yearly
            sub.subscription_start = date.today()
            sub.subscription_end = date.today() + timedelta(days=365)
            sub.save()
        self.message_user(request, f'{queryset.count()} users ko Yearly plan activate kiya gaya.')
    activate_yearly.short_description = '✅ Yearly Plan Activate Karo'

    def suspend_user(self, request, queryset):
        queryset.update(status='suspended')
        self.message_user(request, f'{queryset.count()} users ka access band kar diya gaya.')
    suspend_user.short_description = '🚫 Access Band Karo (Suspend)'

    def reset_to_trial(self, request, queryset):
        for sub in queryset:
            sub.status = 'trial'
            sub.trial_end = timezone.now() + timedelta(days=15)
            sub.plan = None
            sub.subscription_start = None
            sub.subscription_end = None
            sub.save()
        self.message_user(request, f'{queryset.count()} users ko 15-day trial pe reset kiya gaya.')
    reset_to_trial.short_description = '🔄 15-Day Trial Pe Reset Karo'


# ─── BUSINESS ────────────────────────────────────────────────────────────────

@admin.register(Business)
class BusinessAdmin(admin.ModelAdmin):
    list_display = ['name', 'type', 'owner', 'phone', 'upi_id', 'created_at']
    search_fields = ['name', 'owner__username']


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ['name', 'business', 'duration_days', 'price']


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ['name', 'phone', 'business', 'created_at']
    search_fields = ['name', 'phone']


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ['customer', 'plan', 'start_date', 'end_date', 'status']
    list_filter = ['status']


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['subscription', 'amount', 'status', 'due_date', 'payment_date']
    list_filter = ['status', 'method']