from rest_framework import serializers
from django.contrib.auth.models import User
from .models import (
    SaaSPlan, UserSaaSSubscription,
    Business, Plan, Customer, Subscription, Payment
)
from django.utils import timezone


class UserSerializer(serializers.ModelSerializer):
    saas_status = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'saas_status']

    def get_saas_status(self, obj):
        try:
            sub = obj.saas_subscription
            return {
                'status': sub.status,
                'is_access_allowed': sub.is_access_allowed,
                'trial_days_remaining': sub.trial_days_remaining,
                'subscription_days_remaining': sub.subscription_days_remaining,
                'trial_end': sub.trial_end,
                'subscription_end': sub.subscription_end,
                'plan_name': sub.plan.name if sub.plan else None,
                'plan_type': sub.plan.plan_type if sub.plan else None,
            }
        except Exception:
            return {
                'status': 'trial',
                'is_access_allowed': True,
                'trial_days_remaining': 15,
                'subscription_days_remaining': 0,
                'trial_end': None,
                'subscription_end': None,
                'plan_name': None,
                'plan_type': None,
            }


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)

    class Meta:
        model = User
        fields = ['username', 'email', 'password', 'first_name', 'last_name']

    def create(self, validated_data):
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data.get('email', ''),
            password=validated_data['password'],
            first_name=validated_data.get('first_name', ''),
            last_name=validated_data.get('last_name', ''),
        )
        # Auto-create 15-day trial
        UserSaaSSubscription.objects.create(user=user)
        return user


class SaaSPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = SaaSPlan
        fields = '__all__'


class BusinessSerializer(serializers.ModelSerializer):
    class Meta:
        model = Business
        fields = '__all__'
        read_only_fields = ['owner']


class PlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = Plan
        fields = '__all__'


class CustomerSerializer(serializers.ModelSerializer):
    active_subscription = serializers.SerializerMethodField()

    class Meta:
        model = Customer
        fields = '__all__'

    def get_active_subscription(self, obj):
        sub = obj.subscriptions.filter(status='active').first()
        if sub:
            return {
                'id': sub.id,
                'plan_name': sub.plan.name if sub.plan else None,
                'end_date': sub.end_date,
                'days_remaining': sub.days_remaining,
                'status': sub.status,
            }
        return None


class SubscriptionSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source='customer.name', read_only=True)
    customer_phone = serializers.CharField(source='customer.phone', read_only=True)
    plan_name = serializers.CharField(source='plan.name', read_only=True)
    plan_price = serializers.DecimalField(source='plan.price', max_digits=10, decimal_places=2, read_only=True)
    days_remaining = serializers.ReadOnlyField()

    class Meta:
        model = Subscription
        fields = '__all__'


class PaymentSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source='subscription.customer.name', read_only=True)
    plan_name = serializers.CharField(source='subscription.plan.name', read_only=True)

    class Meta:
        model = Payment
        fields = '__all__'