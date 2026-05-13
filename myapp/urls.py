from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from . import views

router = DefaultRouter()
router.register(r'businesses', views.BusinessViewSet, basename='business')
router.register(r'plans', views.PlanViewSet, basename='plan')
router.register(r'customers', views.CustomerViewSet, basename='customer')
router.register(r'subscriptions', views.SubscriptionViewSet, basename='subscription')
router.register(r'payments', views.PaymentViewSet, basename='payment')

urlpatterns = [
    # Auth
    path('auth/register/', views.RegisterView.as_view(), name='register'),
    path('auth/login/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('auth/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('auth/me/', views.me, name='me'),

    # SaaS
    path('saas/plans/', views.saas_plans, name='saas_plans'),
    path('saas/my-status/', views.my_saas_status, name='my_saas_status'),

    # Dashboard
    path('dashboard/', views.dashboard, name='dashboard'),

    # Resources
    path('', include(router.urls)),
]