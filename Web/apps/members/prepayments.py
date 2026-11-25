from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from .models import Membership, Payment, Socio
from apps.analytics.demo_clock import today as domain_today

def refresh_memberships():
    today = domain_today()
    Membership.objects.filter(status__in=["active", "frozen", "prepaid"], end_date__lt=today).update(status="expired")
    # Paid future periods become current on their start date.
    for pk in Membership.objects.filter(status="prepaid", start_date__lte=today).values_list("pk", flat=True):
        with transaction.atomic():
            item = Membership.objects.select_for_update().get(pk=pk)
            Socio.objects.select_for_update().get(pk=item.socio_id)
            if not Membership.objects.filter(socio_id=item.socio_id, status__in=["active","frozen"]).exclude(pk=pk).exists():
                item.status = "active"
                item.save(update_fields=["status"])

@transaction.atomic
def save_payment(payment):
    if not payment.membership_id:
        raise ValidationError("Selecciona la membresía que corresponde al pago.")
    membership = Membership.objects.select_for_update().get(pk=payment.membership_id)
    Socio.objects.select_for_update().get(pk=membership.socio_id)
    if membership.socio_id != payment.socio_id:
        raise ValidationError("La membresía pertenece a otro socio.")
    if membership.agreed_amount is None:
        raise ValidationError("La membresía no tiene un importe calculado.")
    payment.amount = membership.agreed_amount
    if payment.pk:
        original = Payment.objects.select_for_update().get(pk=payment.pk)
        if original.status in ("paid", "refunded"):
            raise ValidationError("Los pagos confirmados se conservan sin edición. El flujo de reembolso está pendiente.")
    if payment.status == "refunded":
        raise ValidationError("El flujo de reembolso está pendiente; no registres un reembolso como un pago nuevo.")
    if payment.status == "paid":
        if Payment.objects.filter(membership=membership,status="paid").exclude(pk=payment.pk).exists():
            raise ValidationError("Este período ya tiene un pago confirmado.")
        if membership.status != "pending":
            raise ValidationError("Solo se puede confirmar el pago de una membresía pendiente.")
        today = domain_today()
        if not membership.end_date or membership.end_date < today:
            raise ValidationError("El período debe tener vencimiento y no haber terminado.")
        others = Membership.objects.filter(socio_id=membership.socio_id,status__in=["active","frozen","prepaid"]).exclude(pk=membership.pk)
        if others.filter(start_date__lte=membership.end_date).filter(Q(end_date__isnull=True)|Q(end_date__gte=membership.start_date)).exists():
            raise ValidationError("El período se superpone con otra membresía pagada. La renovación debe empezar después de su vencimiento.")
        membership.status = "prepaid" if membership.start_date > today else "active"
        membership.save(update_fields=["status"])
    payment.save()
