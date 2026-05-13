from rest_framework import viewsets, status, generics
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from django.contrib.auth.models import User
from django.utils import timezone
from django.db.models import Sum, Q
from datetime import timedelta, date
from .models import (
    SaaSPlan, UserSaaSSubscription,
    Business, Plan, Customer, Subscription, Payment
)
from .serializers import (
    UserSerializer, RegisterSerializer, SaaSPlanSerializer,
    BusinessSerializer, PlanSerializer, CustomerSerializer,
    SubscriptionSerializer, PaymentSerializer
)


# ─── ACCESS CHECK MIXIN ──────────────────────────────────────────────────────

def check_saas_access(user):
    """Returns (allowed: bool, reason: str)"""
    try:
        sub = user.saas_subscription
        # Auto-expire trial
        if sub.status == 'trial' and sub.trial_end and sub.trial_end < timezone.now():
            sub.status = 'expired'
            sub.save()
        # Auto-expire active subscription
        if sub.status == 'active' and sub.subscription_end and sub.subscription_end < date.today():
            sub.status = 'expired'
            sub.save()
        return sub.is_access_allowed, sub.status
    except UserSaaSSubscription.DoesNotExist:
        # Create trial if missing
        UserSaaSSubscription.objects.create(user=user)
        return True, 'trial'


class SaaSAccessMixin:
    """Ye mixin lagao ViewSets mein access control ke liye"""
    def get_queryset(self):
        allowed, reason = check_saas_access(self.request.user)
        if not allowed:
            return self.queryset.model.objects.none()
        return super().get_queryset()

    def create(self, request, *args, **kwargs):
        allowed, reason = check_saas_access(request.user)
        if not allowed:
            return Response(
                {'error': 'access_blocked', 'reason': reason},
                status=status.HTTP_403_FORBIDDEN
            )
        return super().create(request, *args, **kwargs)


# ─── AUTH ────────────────────────────────────────────────────────────────────

class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def me(request):
    # Auto-check and update SaaS status
    check_saas_access(request.user)
    serializer = UserSerializer(request.user)
    return Response(serializer.data)


# ─── SAAS PLANS (public) ─────────────────────────────────────────────────────

@api_view(['GET'])
@permission_classes([AllowAny])
def saas_plans(request):
    """Tumhare SaaS plans — Monthly aur Yearly"""
    plans = SaaSPlan.objects.filter(is_active=True)
    serializer = SaaSPlanSerializer(plans, many=True)
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def my_saas_status(request):
    """Current user ka SaaS subscription status"""
    allowed, reason = check_saas_access(request.user)
    try:
        sub = request.user.saas_subscription
        return Response({
            'status': sub.status,
            'is_access_allowed': allowed,
            'trial_days_remaining': sub.trial_days_remaining,
            'subscription_days_remaining': sub.subscription_days_remaining,
            'trial_end': sub.trial_end,
            'subscription_end': sub.subscription_end,
            'plan': SaaSPlanSerializer(sub.plan).data if sub.plan else None,
        })
    except UserSaaSSubscription.DoesNotExist:
        return Response({'status': 'trial', 'is_access_allowed': True})


# ─── DASHBOARD ───────────────────────────────────────────────────────────────

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def dashboard(request):
    allowed, reason = check_saas_access(request.user)
    if not allowed:
        return Response({'error': 'access_blocked', 'reason': reason}, status=403)

    business_id = request.query_params.get('business_id')
    if not business_id:
        business = Business.objects.filter(owner=request.user).first()
        if not business:
            return Response({'error': 'No business found'}, status=404)
        business_id = business.id

    today = timezone.now().date()
    two_days_later = today + timedelta(days=2)
    month_start = today.replace(day=1)

    customers = Customer.objects.filter(business_id=business_id)
    subscriptions = Subscription.objects.filter(customer__business_id=business_id)
    subscriptions.filter(end_date__lt=today, status='active').update(status='expired')

    data = {
        'total_customers': customers.count(),
        'active_subscriptions': subscriptions.filter(status='active').count(),
        'expired_subscriptions': subscriptions.filter(status='expired').count(),
        'due_today': Payment.objects.filter(
            subscription__customer__business_id=business_id,
            due_date=today, status='unpaid'
        ).count(),
        'expiring_soon': subscriptions.filter(
            end_date__gte=today, end_date__lte=two_days_later, status='active'
        ).count(),
        'total_revenue_month': Payment.objects.filter(
            subscription__customer__business_id=business_id,
            payment_date__gte=month_start, status='paid'
        ).aggregate(total=Sum('amount'))['total'] or 0,
        'unpaid_count': Payment.objects.filter(
            subscription__customer__business_id=business_id, status='unpaid'
        ).count(),
    }
    return Response(data)


# ─── BUSINESS ────────────────────────────────────────────────────────────────

class BusinessViewSet(viewsets.ModelViewSet):
    serializer_class = BusinessSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Business.objects.filter(owner=self.request.user)

    def perform_create(self, serializer):
        allowed, _ = check_saas_access(self.request.user)
        if not allowed:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied('SaaS subscription expired.')
        serializer.save(owner=self.request.user)


# ─── PLANS ───────────────────────────────────────────────────────────────────

class PlanViewSet(viewsets.ModelViewSet):
    serializer_class = PlanSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Plan.objects.filter(business__owner=self.request.user)


# ─── CUSTOMERS ───────────────────────────────────────────────────────────────

class CustomerViewSet(viewsets.ModelViewSet):
    serializer_class = CustomerSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = Customer.objects.filter(business__owner=self.request.user)
        business_id = self.request.query_params.get('business_id')
        search = self.request.query_params.get('search')
        if business_id:
            qs = qs.filter(business_id=business_id)
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(phone__icontains=search))
        return qs


# ─── SUBSCRIPTIONS ───────────────────────────────────────────────────────────

class SubscriptionViewSet(viewsets.ModelViewSet):
    serializer_class = SubscriptionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = Subscription.objects.filter(customer__business__owner=self.request.user)
        business_id = self.request.query_params.get('business_id')
        status_filter = self.request.query_params.get('status')
        customer_id = self.request.query_params.get('customer_id')
        if business_id:
            qs = qs.filter(customer__business_id=business_id)
        if status_filter:
            qs = qs.filter(status=status_filter)
        if customer_id:
            qs = qs.filter(customer_id=customer_id)
        today = timezone.now().date()
        qs.filter(end_date__lt=today, status='active').update(status='expired')
        return qs.order_by('-created_at')

    @action(detail=False, methods=['get'])
    def expiring_soon(self, request):
        today = timezone.now().date()
        two_days_later = today + timedelta(days=2)
        qs = self.get_queryset().filter(
            end_date__gte=today, end_date__lte=two_days_later, status='active'
        )
        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)


# ─── PAYMENTS ────────────────────────────────────────────────────────────────

class PaymentViewSet(viewsets.ModelViewSet):
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = Payment.objects.filter(subscription__customer__business__owner=self.request.user)
        business_id = self.request.query_params.get('business_id')
        status_filter = self.request.query_params.get('status')
        if business_id:
            qs = qs.filter(subscription__customer__business_id=business_id)
        if status_filter:
            qs = qs.filter(status=status_filter)
        return qs.order_by('-created_at')

    @action(detail=True, methods=['post'])
    def mark_paid(self, request, pk=None):
        payment = self.get_object()
        payment.status = 'paid'
        payment.payment_date = timezone.now().date()
        payment.method = request.data.get('method', 'cash')
        payment.save()
        serializer = self.get_serializer(payment)
        return Response(serializer.data)