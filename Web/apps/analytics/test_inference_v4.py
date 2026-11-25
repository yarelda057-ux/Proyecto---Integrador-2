from datetime import date, timedelta

from django.test import TestCase

from apps.analytics.inference import member_inputs
from apps.members.models import DailyAppUsage, Membership, Payment, Plan, Socio


class MembershipExpiryFeatureTests(TestCase):
    def setUp(self):
        self.socio = Socio.objects.create(
            dni="87654321", first_name="Caso", last_name="Prueba", gender="F",
            date_of_birth=date(1998, 4, 1), joined_on=date(2026, 1, 1),
        )
        self.plan = Plan.objects.get_or_create(
            name="Smart", defaults={"target_months": 8, "monthly_price": 100},
        )[0]
        self.membership = Membership.objects.create(
            socio=self.socio, plan=self.plan, start_date=date(2026, 1, 1),
            end_date=date(2026, 2, 28), status="active",
        )
        for offset in range(30):
            DailyAppUsage.objects.create(
                socio=self.socio, day=date(2026, 1, 2) + timedelta(days=offset), usage_count=0,
            )

    def test_uses_only_membership_paid_at_cutoff(self):
        Payment.objects.create(
            socio=self.socio, membership=self.membership,
            paid_on=date(2026, 1, 1), amount=200, status="paid",
        )
        raw, snapshot = member_inputs(
            self.socio, date(2026, 1, 2), date(2026, 1, 31),
            include_membership_expiry=True,
        )
        self.assertEqual(raw["dias_para_vencimiento"], 28)
        self.assertEqual(snapshot["membership_days_to_expiry"], 28)

    def test_rejects_expiry_without_approved_payment(self):
        with self.assertRaisesMessage(ValueError, "no tiene pago aprobado"):
            member_inputs(
                self.socio, date(2026, 1, 2), date(2026, 1, 31),
                include_membership_expiry=True,
            )
