"""
Run this command to create Monthly and Yearly SaaS plans:
  python manage.py create_saas_plans
"""
from django.core.management.base import BaseCommand
from myapp.models import SaaSPlan


class Command(BaseCommand):
    help = 'Create default SaaS plans (Monthly + Yearly)'

    def handle(self, *args, **kwargs):
        # Monthly Plan
        monthly, created = SaaSPlan.objects.get_or_create(
            plan_type='monthly',
            defaults={
                'name': 'Monthly Plan',
                'price': 299,
                'duration_days': 30,
                'description': 'Unlimited customers, 1 business, all features',
                'is_active': True,
            }
        )
        if created:
            self.stdout.write(self.style.SUCCESS('✅ Monthly Plan created: ₹299/month'))
        else:
            self.stdout.write('Monthly Plan already exists')

        # Yearly Plan
        yearly, created = SaaSPlan.objects.get_or_create(
            plan_type='yearly',
            defaults={
                'name': 'Yearly Plan',
                'price': 2499,
                'duration_days': 365,
                'description': 'Unlimited customers, multiple businesses, priority support',
                'is_active': True,
            }
        )
        if created:
            self.stdout.write(self.style.SUCCESS('✅ Yearly Plan created: ₹2499/year'))
        else:
            self.stdout.write('Yearly Plan already exists')

        self.stdout.write(self.style.SUCCESS('\nDone! Ab admin panel mein dekho.'))