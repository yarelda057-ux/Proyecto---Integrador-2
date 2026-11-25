from datetime import date,timedelta
from unittest.mock import patch
from pathlib import Path
from django.test import TestCase,override_settings
from tempfile import TemporaryDirectory
from apps.analytics.test_outcomes import OutcomeTests
from apps.analytics.models import PredictionRun,Prediction,ObservedOutcome
from apps.analytics.inference import execute
from apps.analytics.automation import weekly_date,weekly_predictions,check_finished_periods
from apps.analytics.job_lock import job_lock

class StubModel:
    classes_=['Alta','Baja','Media']
    def predict(self,frame): return ['Alta']*len(frame)
    def predict_proba(self,frame): return [[.8,.1,.1]]*len(frame)

class AutomationTests(TestCase):
    def setUp(self):
        OutcomeTests.setUp(self)
        self.directory=TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.override=override_settings(BASE_DIR=Path(self.directory.name))
        self.override.enable();self.addCleanup(self.override.disable)

    def test_weekly_cutoff_for_late_execution(self):
        self.assertEqual(weekly_date(date(2026,11,24)),date(2026,11,23))
        with patch('apps.analytics.automation.execute',return_value=self.run) as action:
            report=weekly_predictions(date(2026,11,24))
        self.assertFalse(report['errors'])
        self.assertEqual(action.call_count,3)
        for call in action.call_args_list:
            self.assertEqual(call.kwargs['as_of'],date(2026,11,23))

    def test_completed_cutoff_reused(self):
        with patch('apps.analytics.inference.artifact',return_value=(Path('test.pkl'),'test',{})),patch(
            'apps.analytics.inference._execute') as action:
            result=execute('adherence',self.user,as_of=date(2026,2,1))
        self.assertEqual(result.pk,self.run.pk)
        action.assert_not_called()

    def test_new_model_replaces_active_cutoff_without_erasing_old_run(self):
        from apps.analytics.models import MLModel
        new_model=MLModel.objects.create(objective='adherence',algorithm='test',version='v2',dataset_version='longitudinal-v2')
        def create_new_run(*args):
            return PredictionRun.objects.create(objective='adherence',model=new_model,status='completed',
                period_start=date(2026,1,2),period_end=date(2026,1,31))
        with patch('apps.analytics.inference.artifact',return_value=(Path('v2.pkl'),'v2',{})),patch(
            'apps.analytics.inference._execute',side_effect=create_new_run) as action:
            new_run=execute('adherence',self.user,as_of=date(2026,2,1))
            self.assertEqual(execute('adherence',self.user,as_of=date(2026,2,1)).pk,new_run.pk)
        self.run.refresh_from_db()
        self.assertTrue(self.run.is_archived)
        self.assertFalse(new_run.is_archived)
        self.assertEqual(PredictionRun.objects.filter(objective='adherence',period_end=date(2026,1,31),is_archived=False).count(),1)
        self.assertEqual(action.call_count,1)

    def test_lock_prevents_parallel_write(self):
        with job_lock('same'):
            with self.assertRaises(ValueError):
                with job_lock('same'): pass
        with job_lock('same'): pass

    def test_failure_retries_same_run_and_then_deduplicates(self):
        self.prediction.delete()
        self.run.status='failed';self.run.save()
        values={f.name:getattr(self.snapshot,f.name) for f in self.snapshot._meta.fields
            if f.name not in ['id','socio','cutoff_date','feature_version','created_at']}
        bundle={'modelo':StubModel(),'columnas':['x']}
        with patch('apps.analytics.inference.artifact',return_value=(Path('test.pkl'),'test',bundle)),patch(
            'apps.analytics.inference.candidates',return_value=([(self.socio,{'x':1},values)],[])):
            with patch.object(bundle['modelo'],'predict',side_effect=RuntimeError('simulated failure')):
                with self.assertRaises(RuntimeError):execute('adherence',self.user,as_of=date(2026,2,1))
            self.run.refresh_from_db();self.assertEqual(self.run.status,'failed')
            self.assertEqual(Prediction.objects.count(),0)
            result=execute('adherence',self.user,as_of=date(2026,2,1))
            self.assertEqual(result.pk,self.run.pk)
            execute('adherence',self.user,as_of=date(2026,2,1))
        self.assertEqual(PredictionRun.objects.count(),1)
        self.assertEqual(Prediction.objects.count(),1)

    def test_daily_waits_for_complete_day_and_does_not_duplicate(self):
        end=self.snapshot.cutoff_date+timedelta(days=30)
        self.assertEqual(check_finished_periods(end)['created'],0)
        self.assertEqual(check_finished_periods(end+timedelta(days=1))['created'],1)
        self.assertEqual(check_finished_periods(end+timedelta(days=2))['created'],0)
        self.assertEqual(ObservedOutcome.objects.count(),1)

    def test_permanence_requires_sixty_days(self):
        self.run.objective='permanence';self.run.save()
        with patch('apps.analytics.automation.verify',return_value=(None,True)) as check:
            self.assertEqual(check_finished_periods(self.snapshot.cutoff_date+timedelta(days=60))['created'],0)
            check.assert_not_called()
            self.assertEqual(check_finished_periods(self.snapshot.cutoff_date+timedelta(days=61))['created'],1)
