import csv
from django import forms
from django.core.exceptions import PermissionDenied
from django.db.models import Count,Sum
from django.http import HttpResponse
from django.shortcuts import render
from apps.members.models import GymAttendance,Payment,Membership,ClassReservation
from apps.retention.models import RetentionAction
from .models import Prediction,ObservedOutcome

class ReportFilter(forms.Form):
    start=forms.DateField(label="Desde",required=False,widget=forms.DateInput(attrs={"type":"date","class":"control"}))
    end=forms.DateField(label="Hasta",required=False,widget=forms.DateInput(attrs={"type":"date","class":"control"}))
    def clean(self):
        values=super().clean()
        if values.get("start") and values.get("end") and values["end"]<values["start"]:
            raise forms.ValidationError("La fecha final debe ser posterior a la inicial.")
        return values

def report_page(request):
    if not (request.user.is_superuser or request.user.role in ("admin","retention","operations")):
        raise PermissionDenied
    form=ReportFilter(request.GET)
    rows=[]
    if form.is_valid():
        start,end=form.cleaned_data.get("start"),form.cleaned_data.get("end")
        def period(qs,field):
            if start: qs=qs.filter(**{field+"__gte":start})
            if end: qs=qs.filter(**{field+"__lte":end})
            return qs
        rows=[
            ("Ingresos",period(GymAttendance.objects.all(),"checked_in_at__date").count()),
            ("Membresías iniciadas",period(Membership.objects.all(),"start_date").count()),
            ("Reservas creadas",period(ClassReservation.objects.all(),"reserved_at__date").count()),
            ("Reservas con asistencia",period(ClassReservation.objects.filter(status="attended"),"reserved_at__date").count()),
        ]
        if request.user.role in ("admin","retention") or request.user.is_superuser:
            predictions=period(Prediction.objects.filter(run__status="completed",run__is_archived=False),"created_at__date")
            for item in predictions.values("run__objective","predicted_value").annotate(total=Count("pk")):
                rows.append((f'{dict(adherence="Adherencia",permanence="Permanencia",churn="Abandono").get(item["run__objective"],item["run__objective"])} · {item["predicted_value"]}',item["total"]))
            actions=period(RetentionAction.objects.all(),"created_at__date")
            rows.append(("Acciones de retención registradas",actions.count()))
            rows.append(("Resultados observados registrados",period(ObservedOutcome.objects.all(),"observed_at__date").count()))
        if request.user.role=="admin" or request.user.is_superuser:
            paid=period(Payment.objects.filter(status="paid"),"paid_on")
            rows.append(("Importe total de pagos confirmados",paid.aggregate(total=Sum("amount"))["total"] or 0))
        if request.GET.get("export")=="csv":
            response=HttpResponse(content_type="text/csv; charset=utf-8")
            response["Content-Disposition"]='attachment; filename="reporte-sede.csv"'
            writer=csv.writer(response)
            writer.writerow(["Indicador","Valor","Desde","Hasta"])
            for label,value in rows: writer.writerow([label,value,start or "",end or ""])
            return response
    return render(request,"modules/reports.html",{"form":form,"rows":rows})
