from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from .models import PredictionRun, RelationshipDeparture
from .outcomes import outcome_status, verify
from apps.dashboard.pagination import pagination_context

class DepartureForm(forms.ModelForm):
    class Meta:
        model = RelationshipDeparture
        fields = ("socio", "effective_on", "reason")
        widgets = {"effective_on": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "control"

    def clean_effective_on(self):
        day = self.cleaned_data["effective_on"]
        if day > timezone.localdate():
            raise forms.ValidationError("La baja observada no puede estar en el futuro.")
        return day

    def clean(self):
        data = super().clean()
        if data.get("socio") and data.get("effective_on") and data["effective_on"] < data["socio"].joined_on:
            self.add_error("effective_on", "La baja no puede ser anterior a la afiliación.")
        return data

@login_required
def outcomes_page(request):
    if not (request.user.is_superuser or request.user.role in ("admin", "retention")):
        raise PermissionDenied
    runs = PredictionRun.objects.filter(status="completed", is_archived=False).select_related("model").order_by("-period_end", "-pk")
    run_id = request.GET.get("run")
    run = get_object_or_404(runs, pk=run_id) if run_id else runs.first()
    form = DepartureForm(request.POST if request.POST.get("action") == "departure" else None)
    if request.method == "POST":
        if request.POST.get("action") == "verify":
            if not run:
                messages.error(request, "Selecciona una ejecución.")
            else:
                created = 0
                errors = {}
                for prediction in run.predictions.select_related("socio", "feature_snapshot", "run__model"):
                    try:
                        _, added = verify(prediction, request.user, records_complete=True)
                        created += int(added)
                    except ValueError as exc:
                        errors[str(exc)] = errors.get(str(exc), 0) + 1
                messages.success(request, f"{created} resultados guardados. Los resultados existentes se conservaron.")
                for reason, count in errors.items():
                    messages.warning(request, f"{count} pendientes: {reason}")
            return redirect(request.get_full_path())
        elif request.POST.get("action") == "departure" and form.is_valid():
            obj = form.save(commit=False)
            obj.recorded_by = request.user
            try:
                obj.save()
                messages.success(request, "Baja definitiva observada registrada. Este registro documenta el hecho; no modifica pagos ni membresías.")
                return redirect(request.get_full_path())
            except IntegrityError:
                form.add_error(None, "Ya existe una baja para este socio en esa fecha.")
    predictions = run.predictions.select_related("socio", "feature_snapshot", "run__model", "observed_outcome") if run else []
    all_rows = [(p, outcome_status(p)) for p in predictions]
    hits = sum(info["comparison"] == "Acierto" for _, info in all_rows)
    misses = sum(info["comparison"] == "Error" for _, info in all_rows)
    query = request.GET.get("q", "").strip()
    comparison = request.GET.get("comparison", "")
    rows = all_rows
    for term in query.split():
        rows = [(p, info) for p, info in rows if term.casefold() in f"{p.socio.dni} {p.socio.first_name} {p.socio.last_name}".casefold()]
    if comparison == "hit":
        rows = [(p, info) for p, info in rows if info["comparison"] == "Acierto"]
    elif comparison == "miss":
        rows = [(p, info) for p, info in rows if info["comparison"] == "Error"]
    elif comparison == "pending":
        rows = [(p, info) for p, info in rows if info["status"].startswith("Pendiente")]
    page = Paginator(rows, 30).get_page(request.GET.get("page"))
    return render(request, "analytics/outcomes.html", dict(run=run, runs=runs, page=page,
        hits=hits, misses=misses, comparable=hits+misses, form=form, query=query, comparison=comparison,
        **pagination_context(request, page),
        departures=RelationshipDeparture.objects.select_related("socio", "recorded_by")[:20]))
