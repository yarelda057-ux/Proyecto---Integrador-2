from datetime import date
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from apps.dashboard.pagination import pagination_context
from apps.members import models as m
from apps.analytics import models as a
from apps.accounts.models import StaffUser
from apps.accounts.forms import StaffAccountForm
from django.contrib.auth import update_session_auth_hash
from apps.members.prepayments import refresh_memberships, save_payment
from apps.members.purchase_forms import MembershipPurchaseForm, MembershipPaymentForm
MODULES = {
 "socios": ("Socios", m.Socio, "dni first_name last_name date_of_birth gender email phone status", "reception"),
 "membresias": ("Membresías", m.Membership, "socio plan start_date end_date agreed_amount status", "reception"),
 "planes": ("Planes", m.Plan, "name monthly_price target_months is_active", ""),
 "pagos": ("Pagos", m.Payment, "socio membership paid_on amount status rejection_reason", "reception"),
 "ingresos": ("Ingresos", m.GymAttendance, "socio checked_in_at source", "reception"),
 "instructores": ("Instructores", m.Instructor, "dni first_name last_name email phone is_active", "operations"),
 "clases": ("Clases", m.FitnessClass, "name description is_active", "operations"),
 "cronograma": ("Cronograma", m.ClassSession, "fitness_class instructor starts_at ends_at capacity status", "operations reception"),
 "reservas": ("Reservas y asistencia", m.ClassReservation, "socio session status", "operations reception"),
 "uso-app": ("Uso diario de aplicación", m.DailyAppUsage, "socio day usage_count", "reception retention"),
 "reclamos": ("Reclamos", m.Complaint, "socio created_at description status", "reception retention"),
 "cambios-plan": ("Historial de cambios de plan", m.PlanChange, "socio previous_membership new_membership authorized_by effective_on reason", None),
 "adherencia": ("Adherencia", a.Prediction, "socio predicted_value score risk_level created_at", None),
 "permanencia": ("Permanencia", a.Prediction, "socio predicted_value score risk_level created_at", None),
 "abandono": ("Abandono", a.Prediction, "socio predicted_value score risk_level created_at", None),
 "modelos": ("Modelos entrenados", a.MLModel, "objective algorithm version dataset_version trained_at is_active", None),
 "ejecuciones": ("Historial de predicciones", a.PredictionRun, "objective model status period_start period_end completed_count created_at", None),
 "resultados": ("Resultados observados", a.ObservedOutcome, "prediction observed_value period_start period_end", "retention"),
 "personal": ("Personal y roles", StaffUser, "first_name last_name email phone role is_active", ""),
}
FIELD_LABELS = {"socio":"Socio", "membership":"Membresía a pagar", "plan":"Plan", "fitness_class":"Clase", "instructor":"Instructor", "session":"Sesión de clase", "prediction":"Predicción asociada", "model":"Modelo", "previous_membership":"Membresía anterior", "new_membership":"Nueva membresía", "authorized_by":"Autorizado por", "first_name":"Nombres", "last_name":"Apellidos", "is_active":"Activo", "role":"Rol", "target_months":"Meta de permanencia (meses)"}

OBJECTIVES = {"adherencia":"adherence", "permanencia":"permanence", "abandono":"churn"}

RELATED_SEARCH = {
    "membresias": ("socio__dni", "socio__first_name", "socio__last_name", "plan__name"),
    "pagos": ("socio__dni", "socio__first_name", "socio__last_name", "membership__plan__name"),
    "ingresos": ("socio__dni", "socio__first_name", "socio__last_name"),
    "cronograma": ("fitness_class__name", "instructor__dni", "instructor__first_name", "instructor__last_name"),
    "reservas": ("socio__dni", "socio__first_name", "socio__last_name", "session__fitness_class__name"),
    "uso-app": ("socio__dni", "socio__first_name", "socio__last_name"),
    "reclamos": ("socio__dni", "socio__first_name", "socio__last_name"),
    "cambios-plan": ("socio__dni", "socio__first_name", "socio__last_name", "new_membership__plan__name"),
    "ejecuciones": ("model__algorithm", "model__dataset_version", "model__version"),
}

DATE_SEARCH = {
    "socios": "joined_on", "membresias": "start_date", "pagos": "paid_on",
    "ingresos": "checked_in_at__date", "cronograma": "starts_at__date",
    "reservas": "reserved_at__date", "uso-app": "day", "reclamos": "created_at__date",
    "cambios-plan": "effective_on", "ejecuciones": "period_end",
    "modelos": "created_at__date", "personal": "date_joined__date",
}


def valid_date(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None

def allowed(user, slug):
    if user.is_superuser or user.role == "admin":
        return True
    if slug == "planes":
        return user.role == "reception"
    if slug in ("personal", "modelos", "ejecuciones"):
        return False
    if slug in OBJECTIVES or slug == "resultados":
        return user.role == "retention"
    return True

def display(obj, field):
    value = getattr(obj, "get_"+field+"_display", lambda: getattr(obj, field))()
    return "—" if value is None or value == "" else ("Sí" if value is True else "No" if value is False else value)

@login_required
def module(request, slug):
    if slug not in MODULES:
        from django.http import Http404
        raise Http404
    if not allowed(request.user, slug):
        raise PermissionDenied
    if slug == "resultados":
        from apps.analytics.outcome_views import outcomes_page
        return outcomes_page(request)
    if slug in OBJECTIVES:
        from apps.analytics.views import prediction_page
        return prediction_page(request, slug)
    title, model, field_string, roles = MODULES[slug]
    fields = field_string.split()
    writable = roles is not None and (request.user.is_superuser or request.user.role == "admin" or request.user.role in roles.split())
    if slug in ("membresias", "pagos", "ingresos", "reservas"):
        refresh_memberships()
    if request.method == "POST" and request.POST.get("cancelar_sesion"):
        if slug != "cronograma" or not writable:
            raise PermissionDenied
        with transaction.atomic():
            session = get_object_or_404(m.ClassSession.objects.select_for_update(), pk=request.POST["cancelar_sesion"])
            if session.status != "scheduled" or session.ends_at <= timezone.now():
                messages.error(request, "Solo se puede cancelar una sesión programada que no haya finalizado.")
            else:
                session.status = "cancelled"
                session.save(update_fields=["status"])
                session.reservations.filter(status="reserved").update(status="cancelled")
                messages.success(request, "Sesión cancelada. Las reservas pendientes también fueron canceladas.")
        return redirect("module", slug=slug)
    if slug in ("cronograma", "reservas"):
        m.ClassSession.objects.filter(status="scheduled", ends_at__lte=timezone.now()).update(status="completed")
    if slug == "ingresos" and request.GET.get("editar"):
        raise PermissionDenied
    if request.method == "POST" and request.POST.get("asistencia"):
        if slug != "reservas" or not writable:
            raise PermissionDenied
        with transaction.atomic():
            reservation = get_object_or_404(m.ClassReservation.objects.select_for_update().select_related("session"), pk=request.POST["asistencia"])
            if reservation.status == "attended":
                messages.info(request, "La asistencia ya estaba registrada.")
            elif reservation.status != "reserved" or reservation.session.status == "cancelled":
                messages.error(request, "Solo puedes registrar asistencia para una reserva vigente.")
            elif reservation.session.starts_at > timezone.now():
                messages.error(request, "La clase todavía no ha comenzado.")
            else:
                reservation.status = "attended"
                reservation.save(update_fields=["status"])
                messages.success(request, "Asistencia registrada.")
        return redirect("module", slug=slug)
    qs = model.objects.all()
    if slug == "personal" and not request.user.is_superuser:
        qs = qs.filter(is_superuser=False)
    if slug == "ejecuciones":
        qs = qs.filter(is_archived=False)
    if slug == "socios":
        qs = qs.filter(deleted_at__isnull=True)
    if slug in OBJECTIVES:
        qs = qs.filter(run__objective=OBJECTIVES[slug])
    query = request.GET.get("q", "").strip()
    if query:
        searchable = [field.name for field in model._meta.fields
                      if field.get_internal_type() in ("CharField", "EmailField", "TextField")]
        searchable += RELATED_SEARCH.get(slug, ())
        for term in query.split():
            condition = Q()
            for field in searchable:
                condition |= Q(**{field + "__icontains": term})
            qs = qs.filter(condition)
    state_field = next((name for name in ("status", "is_active", "role")
                        if any(field.name == name for field in model._meta.fields)), None)
    state = request.GET.get("state", "")
    state_options = []
    if state_field:
        field = model._meta.get_field(state_field)
        if state_field == "is_active":
            state_options = [("1", "Activo"), ("0", "Inactivo")]
            if state in ("0", "1"):
                qs = qs.filter(is_active=state == "1")
        else:
            state_options = list(field.choices)
            if state in dict(state_options):
                qs = qs.filter(**{state_field: state})
    extra_field = "role" if slug == "personal" else "objective" if slug in ("modelos", "ejecuciones") else None
    extra_value = request.GET.get(extra_field, "") if extra_field else ""
    extra_options = list(model._meta.get_field(extra_field).choices) if extra_field else []
    if extra_value in dict(extra_options):
        qs = qs.filter(**{extra_field: extra_value})
    plan = request.GET.get("plan", "")
    plan_options = list(m.Plan.objects.values_list("pk", "name")) if slug in ("membresias", "pagos") else []
    if plan.isdecimal() and int(plan) in {pk for pk, _ in plan_options}:
        qs = qs.filter(**{("plan_id" if slug == "membresias" else "membership__plan_id"): int(plan)})
    date_lookup = DATE_SEARCH.get(slug)
    date_from = valid_date(request.GET.get("from"))
    date_to = valid_date(request.GET.get("to"))
    if date_lookup and date_from:
        qs = qs.filter(**{date_lookup + "__gte": date_from})
    if date_lookup and date_to:
        qs = qs.filter(**{date_lookup + "__lte": date_to})
    order = request.GET.get("order", "newest")
    if order not in ("newest", "oldest"):
        order = "newest"
    instance = get_object_or_404(qs, pk=request.GET["editar"]) if request.GET.get("editar") else None
    can_cancel = slug == "cronograma" and instance and instance.status == "scheduled"
    original_status = getattr(instance, "status", None)
    locked = bool(instance and ((slug == "membresias" and original_status != "pending") or (slug == "pagos" and original_status in ("paid","refunded")) or (slug == "cronograma" and original_status in ("cancelled","completed"))))
    form = None
    if writable and not locked:
        editable_fields = [f for f in fields if f not in {
            "ingresos": ("checked_in_at", "source"),
            "instructores": () if instance else ("is_active",),
            "membresias": ("status",),
            "cronograma": ("status",),
            "reservas": ("status",),
        }.get(slug, ())]
        Form = forms.modelform_factory(model, fields=editable_fields)
        if slug == "membresias":
            Form = MembershipPurchaseForm
        elif slug == "pagos":
            Form = MembershipPaymentForm
        elif slug == "personal":
            Form = StaffAccountForm
        form = Form(request.POST or None, instance=instance)
        for name, field in form.fields.items():
            field.label = FIELD_LABELS.get(name, field.label)
            field.widget.attrs["class"] = "control"
            if isinstance(field, forms.DateTimeField):
                field.widget = forms.DateTimeInput(attrs={"type":"datetime-local","class":"control"}, format="%Y-%m-%dT%H:%M")
            elif isinstance(field, forms.DateField):
                field.widget = forms.DateInput(attrs={"type":"date","class":"control"}, format="%Y-%m-%d")
            if isinstance(field, forms.ModelChoiceField) and field.queryset.model == m.Socio:
                field.queryset = m.Socio.activos.filter(status="active")
        if slug == "pagos":
            form.fields["membership"].required = True
            form.fields["status"].choices = [(v,l) for v,l in m.Payment.Status.choices if v != "refunded"]
        if slug in ("ingresos", "membresias", "pagos"):
            form.fields["socio"].widget.attrs["data-member-search"] = "true"
        if request.method == "POST":
            if request.POST.get("baja") and slug == "socios":
                get_object_or_404(m.Socio.activos, pk=request.POST["baja"]).soft_delete(request.user)
                return redirect("module", slug=slug)
            if form.is_valid():
                obj = form.save(commit=False)
                if slug == "ingresos":
                    obj.checked_in_at = timezone.now()
                    obj.source = "manual"
                if slug == "membresias" and not obj.pk:
                    obj.status = "pending"
                if slug == "instructores" and not obj.pk:
                    obj.is_active = True
                if slug == "cronograma":
                    obj.status = "completed" if obj.ends_at <= timezone.now() else "scheduled"
                if slug == "socios" and not obj.pk:
                    obj.joined_on = timezone.localdate()
                if slug == "pagos":
                    if obj.membership and obj.membership.socio_id != obj.socio_id:
                        form.add_error("membership", "La membresía pertenece a otro socio.")
                    if obj.amount <= 0:
                        form.add_error("amount", "El monto debe ser mayor que cero.")
                if slug == "ingresos":
                    today = timezone.localdate()
                    if not m.Membership.objects.filter(socio=obj.socio,status="active",start_date__lte=today).filter(Q(end_date__isnull=True)|Q(end_date__gte=today)).exists():
                        form.add_error("socio", "El socio no tiene una membresía vigente.")
                if slug == "reservas" and obj.status == "reserved":
                    if obj.session.reservations.exclude(pk=obj.pk).filter(status__in=["reserved","attended"]).count() >= obj.session.capacity:
                        form.add_error("session", "La sesión no tiene cupos disponibles.")
                if slug == "uso-app" and obj.day > timezone.localdate():
                    form.add_error("day", "No registres actividad futura.")
                if not form.errors:
                    for audit in ("registered_by","recorded_by"):
                        if hasattr(obj, audit+"_id") and not obj.pk:
                            setattr(obj, audit, request.user)
                    try:
                        with transaction.atomic():
                            if slug == "pagos":
                                save_payment(obj)
                            else:
                                obj.save()
                        if slug == "personal" and obj.pk == request.user.pk:
                            update_session_auth_hash(request, obj)
                        messages.success(request, "Registro guardado.")
                        return redirect("module", slug=slug)
                    except ValidationError as exc:
                        form.add_error(None, exc)
                    except IntegrityError:
                        form.add_error(None, "El registro entra en conflicto con otro existente.")
    elif request.method == "POST":
        raise PermissionDenied
    order_field = date_lookup.split("__")[0] if date_lookup else "pk"
    prefix = "" if order == "oldest" else "-"
    order_fields = [prefix + order_field]
    if order_field != "pk":
        order_fields.append(prefix + "pk")
    page = Paginator(qs.order_by(*order_fields),20).get_page(request.GET.get("page"))
    rows = [{"pk":obj.pk,"values":[display(obj,f) for f in fields], "attended":slug == "reservas" and obj.status == "attended", "can_attend":slug == "reservas" and obj.status == "reserved"} for obj in page]
    return render(request,"modules/list.html",dict(title=title,slug=slug,form=form,editing=instance,headers=[FIELD_LABELS.get(f, model._meta.get_field(f).verbose_name) for f in fields],rows=rows,page=page,query=query,writable=writable,prediction=slug in OBJECTIVES, can_cancel=can_cancel, locked=locked,
        state_field=state_field, state=state, state_options=state_options, plan=plan, plan_options=plan_options,
        extra_field=extra_field, extra_value=extra_value, extra_options=extra_options,
        date_lookup=date_lookup, date_from=date_from, date_to=date_to, order=order,
        **pagination_context(request, page),
        plan_prices={str(pk): str(price) if price is not None else None for pk,price in m.Plan.objects.values_list("pk","monthly_price")} if slug == "membresias" else {},
        membership_amounts={str(pk): str(amount) if amount is not None else None for pk,amount in m.Membership.objects.values_list("pk","agreed_amount")} if slug == "pagos" else {}))

@login_required
def reports(request):
    from apps.analytics.reporting import report_page
    return report_page(request)
