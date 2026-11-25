from django.test import SimpleTestCase
from apps.analytics.inference import normalized_metrics, predict_with_bundle


class BinaryModel:
    classes_ = [0, 1]

    def predict_proba(self, frame):
        return [[0.69, 0.31], [0.71, 0.29]]


class ModelIntegrationTests(SimpleTestCase):
    def test_uses_selected_threshold(self):
        labels, probabilities = predict_with_bundle(
            {"modelo": BinaryModel(), "decision_threshold": 0.30}, [1, 2]
        )
        self.assertEqual(labels, [1, 0])
        self.assertEqual(len(probabilities), 2)

    def test_v2_metrics_are_shown_as_held_out_results(self):
        bundle = {
            "outcome_rule_version": "future-30-60-v1",
            "metrics": {"prueba": {
                "etiquetas_matriz": ["0", "1"],
                "exactitud": 0.9,
                "f1_macro": 0.7,
                "metricas_por_clase": {
                    "0": {"precision": 0.9, "recall": 0.9, "soporte": 90},
                    "1": {"precision": 0.6, "recall": 0.5, "soporte": 10},
                },
            }},
        }
        result = normalized_metrics(bundle)
        self.assertEqual(result["outcome_rule_version"], "future-30-60-v1")
        self.assertEqual(result["classification_report"]["1"]["recall"], 0.5)
