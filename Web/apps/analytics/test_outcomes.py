from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
from django.test import TestCase, override_settings
from apps.accounts.models import StaffUser
from apps.members.models import Socio, Plan, Membership, Payment, GymAttendance, PlanChange
from .models import MLModel, FeatureSnapshot, PredictionRun, Prediction, ObservedOutcome, RelationshipDeparture
from .outcomes import calculate, verify, outcome_status, window, RULE_VERSION

@override_settings(TIME_ZONE="America/Lima")
class OutcomeTests(TestCase):
    def setUp(self):
        self.user = StaffUser.objects.create_user("admin@test.example", role="admin")
        self.socio = Socio.objects.create(dni="12345678", first_name="Ana", last_name="Prueba", joined_on=date(2025,1,1))
        self.plan = Plan.objects.get_or_create(name="Smart", defaults={"target_months":8,"monthly_price":100})[0]
        self.model = MLModel.objects.create(objective="adherence", algorithm="test", version="test")
        self.snapshot = FeatureSnapshot.objects.create(socio=self.socio, cutoff_date=date(2026,1,31),
            age=25, gender="F", plan_type="Smart", tenure_days=395, visits_per_week=3,
            days_since_last_visit=0, rejected_payments_3m=0, class_reservations_month=0,
            app_uses_month=0, complaints_6m=0)
        self.run = PredictionRun.objects.create(objective="adherence", model=self.model, status="completed",
            period_start=date(2026,1,2), period_end=date(2026,1,31))
        self.prediction = Prediction.objects.create(run=self.run, socio=self.socio,
            feature_snapshot=self.snapshot, predicted_value="Alta")

    def objective(self, value):
        self.run.objective = value
        self.run.save()
        self.model.objective = value
        self.model.save()

    def membership(self, start, end, status="expired", paid_on=None):
        m = Membership.objects.create(socio=self.socio, plan=self.plan, start_date=start, end_date=end,
            status=status, agreed_amount=100)
        Payment.objects.create(socio=self.socio, membership=m, paid_on=paid_on or start, amount=100, status="paid")
        return m

    def attendance(self, day, hour=9):
        GymAttendance.objects.create(socio=self.socio, checked_in_at=datetime.combine(day, time(hour), tzinfo=ZoneInfo("America/Lima")))

    def test_adherence_thresholds_and_duplicate_days(self):
        start, end = window(self.prediction)
        for count, expected in ((0,"Baja"),(6,"Baja"),(7,"Media"),(14,"Media"),(15,"Alta")):
            with self.subTest(count=count):
                GymAttendance.objects.all().delete()
                for offset in range(count):
                    self.attendance(start+timedelta(days=offset))
                    self.attendance(start+timedelta(days=offset), 18)
                self.attendance(start-timedelta(days=1))
                self.attendance(end+timedelta(days=1))
                result, evidence = calculate(self.prediction)
                self.assertEqual(result, expected)
                self.assertEqual(evidence["distinct_attendance_days"], count)

    def test_local_midnight(self):
        start, end = window(self.prediction)
        self.attendance(start-timedelta(days=1), 23)
        self.attendance(end, 23)
        self.assertEqual(calculate(self.prediction)[1]["distinct_attendance_days"], 1)

    def test_complete_period_and_confirmation_required(self):
        _, end = window(self.prediction)
        with self.assertRaises(ValueError):
            verify(self.prediction, self.user, True, today=end)
        with self.assertRaises(ValueError):
            verify(self.prediction, self.user, False, today=end+timedelta(days=1))
        self.assertFalse(ObservedOutcome.objects.exists())
        verify(self.prediction, self.user, True, today=end+timedelta(days=1))
        self.assertEqual(ObservedOutcome.objects.get().observed_value, "Baja")

    def test_legacy_model_not_counted_as_incorrect(self):
        verify(self.prediction, self.user, True, today=date(2026,6,1))
        self.assertEqual(outcome_status(self.prediction, date(2026,6,1))["comparison"], "No comparable")

    def test_supported_policy_comparison_and_no_overwrite(self):
        self.model.metrics = {"outcome_rule_version": RULE_VERSION}
        self.model.save()
        self.prediction.predicted_value = "Baja"
        self.prediction.save()
        observed, created = verify(self.prediction, self.user, True, today=date(2026,6,1))
        self.assertTrue(created)
        self.assertEqual(outcome_status(self.prediction, date(2026,6,1))["comparison"], "Acierto")
        self.attendance(date(2026,2,1))
        repeated, created = verify(self.prediction, self.user, True, today=date(2026,6,1))
        self.assertFalse(created)
        self.assertEqual(repeated.pk, observed.pk)
        self.assertEqual(repeated.evidence["distinct_attendance_days"], 0)
        self.prediction.predicted_value = "Alta"
        self.assertEqual(outcome_status(self.prediction, date(2026,6,1))["comparison"], "Error")

    def test_churn_seven_and_eight_days(self):
        self.objective("churn")
        _, end = window(self.prediction)
        m = self.membership(date(2026,1,1), end-timedelta(days=7))
        self.assertEqual(calculate(self.prediction)[0], "No abandona")
        m.end_date -= timedelta(days=1)
        m.save()
        self.assertEqual(calculate(self.prediction)[0], "Abandona")

    def test_renewal_before_end_even_after_long_gap(self):
        self.objective("churn")
        self.membership(date(2026,1,1), date(2026,2,1))
        self.membership(date(2026,2,15), date(2026,4,1))
        self.assertEqual(calculate(self.prediction)[0], "No abandona")

    def test_future_payment_cannot_cover_past(self):
        self.objective("churn")
        self.membership(date(2026,1,1), date(2026,2,1))
        self.membership(date(2026,2,15), date(2026,4,1), "pending", paid_on=date(2026,3,10))
        self.assertEqual(calculate(self.prediction)[0], "Abandona")

    def test_permanence_seven_vs_eight_day_gap(self):
        self.objective("permanence")
        self.membership(date(2026,1,1), date(2026,2,10))
        m = self.membership(date(2026,2,18), date(2026,5,1), paid_on=date(2026,2,10))
        self.assertEqual(calculate(self.prediction)[0], "Cumple meta")
        m.start_date += timedelta(days=1)
        m.save()
        self.assertEqual(calculate(self.prediction)[0], "No cumple meta")

    def test_permanence_requires_membership_on_final_day(self):
        self.objective("permanence")
        _, end = window(self.prediction)
        self.membership(date(2026,1,1), end-timedelta(days=1))
        self.assertEqual(calculate(self.prediction)[0], "No cumple meta")

    def test_permanence_gap_crossing_cutoff(self):
        self.objective("permanence")
        self.membership(date(2026,1,1), date(2026,1,25))
        self.membership(date(2026,2,4), date(2026,5,1))
        self.assertEqual(calculate(self.prediction)[0], "No cumple meta")

    def test_plan_switch_is_not_departure(self):
        self.objective("permanence")
        old = self.membership(date(2026,1,1), date(2026,3,1), "cancelled")
        new = self.membership(date(2026,2,10), date(2026,5,1))
        PlanChange.objects.create(socio=self.socio, previous_membership=old, new_membership=new,
            authorized_by=self.user, effective_on=date(2026,2,10))
        self.assertEqual(calculate(self.prediction)[0], "Cumple meta")

    def test_ambiguous_cancellation_waits_for_evidence(self):
        self.objective("churn")
        self.membership(date(2026,1,1), date(2026,4,1), "cancelled")
        with self.assertRaises(ValueError):
            calculate(self.prediction)

    def test_documented_departure_and_soft_delete_are_different(self):
        self.objective("churn")
        self.membership(date(2026,1,1), date(2026,5,1))
        self.socio.soft_delete(self.user)
        self.assertEqual(calculate(self.prediction)[0], "No abandona")
        RelationshipDeparture.objects.create(socio=self.socio, effective_on=date(2026,2,10), reason="Baja confirmada", recorded_by=self.user)
        self.assertEqual(calculate(self.prediction)[0], "Abandona")
        self.objective("permanence")
        self.assertEqual(calculate(self.prediction)[0], "No cumple meta")

    def test_legacy_observation_preserved(self):
        start, end = window(self.prediction)
        old = ObservedOutcome.objects.create(prediction=self.prediction, observed_value="Manual", period_start=start, period_end=end)
        actual, created = verify(self.prediction, self.user, True, today=date(2026,6,1))
        self.assertFalse(created)
        self.assertEqual(actual.pk, old.pk)
        self.assertEqual(outcome_status(self.prediction, date(2026,6,1))["status"], "Registro anterior")

    def test_roles_and_page_rendering(self):
        for role, status in (("admin",200),("retention",200),("reception",403),("operations",403)):
            self.user.role = role
            self.user.save()
            self.client.force_login(self.user)
            self.assertEqual(self.client.get("/modulos/resultados/").status_code, status)
            response = self.client.post("/modulos/resultados/", {"action":"verify", "complete":"yes"})
            self.assertEqual(response.status_code, 302 if status == 200 else 403)
        self.user.is_superuser = True
        self.user.save()
        self.assertEqual(self.client.get("/modulos/resultados/").status_code, 200)

    def test_finished_period_can_be_checked_without_manual_confirmation(self):
        self.client.force_login(self.user)
        self.client.post("/modulos/resultados/", {"action":"verify"})
        self.assertTrue(ObservedOutcome.objects.exists())

    def test_invalid_departure_dates_and_duplicate(self):
        self.client.force_login(self.user)
        for day in ("2099-01-01", "2024-01-01"):
            self.client.post("/modulos/resultados/", {"action":"departure", "socio":self.socio.pk, "effective_on":day, "reason":"Prueba"})
            self.assertFalse(RelationshipDeparture.objects.exists())
        data = {"action":"departure", "socio":self.socio.pk, "effective_on":"2026-02-01", "reason":"Confirmada"}
        self.client.post("/modulos/resultados/", data)
        self.client.post("/modulos/resultados/", data)
        self.assertEqual(RelationshipDeparture.objects.count(), 1)

    def test_snapshot_mismatch_rejected(self):
        self.run.period_end = date(2026,1,30)
        self.run.save()
        with self.assertRaises(ValueError):
            verify(self.prediction, self.user, True, today=date(2026,6,1))
