import calendar
from datetime import date
from decimal import Decimal
from django import forms
from django.utils import timezone
from .models import Membership, Payment, Plan

def add_months(start, months):
    index = start.year * 12 + start.month - 1 + months
    year, month = divmod(index, 12)
    month += 1
    return date(year, month, min(start.day, calendar.monthrange(year, month)[1]))

class MembershipPurchaseForm(forms.ModelForm):
    months = forms.IntegerField(label="Cantidad de meses", min_value=1, max_value=120, initial=1,
        widget=forms.NumberInput(attrs={"min":1,"max":120,"step":1}))
    class Meta:
        model = Membership
        fields = ["socio", "plan", "months", "start_date", "end_date"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        start = self.instance.start_date if self.instance.pk else timezone.localdate()
        self.initial["start_date"] = start
        self.fields["start_date"].disabled = True
        self.fields["end_date"].disabled = True
        self.fields["end_date"].required = False
        self.initial["end_date"] = self.instance.end_date if self.instance.pk else add_months(start, 1)
        if self.instance.pk and self.instance.end_date:
            self.initial["months"] = max(1, (self.instance.end_date.year-start.year)*12+self.instance.end_date.month-start.month)
        self.fields["plan"].queryset = Plan.objects.filter(is_active=True)

    def clean(self):
        data = super().clean()
        plan, months = data.get("plan"), data.get("months")
        start = self.initial["start_date"]
        data["start_date"] = start
        if months:
            data["end_date"] = add_months(start, months)
        if plan and (plan.monthly_price is None or plan.monthly_price <= 0):
            self.add_error("plan", "Configura primero el costo mensual del plan.")
        elif plan and months:
            self.instance.agreed_amount = (plan.monthly_price * months).quantize(Decimal("0.01"))
        return data

class MembershipPaymentForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ["socio", "membership", "paid_on", "amount", "status", "rejection_reason"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["amount"].required = False
        self.fields["amount"].widget.attrs["readonly"] = True
        self.fields["amount"].help_text = "Importe calculado al registrar la membresía."

    def clean(self):
        data = super().clean()
        if data.get("status") == "rejected":
            if not (data.get("rejection_reason") or "").strip():
                self.add_error("rejection_reason", "Indica el motivo por el que se rechazó el pago.")
        else:
            data["rejection_reason"] = ""
        membership = data.get("membership")
        if membership:
            if membership.agreed_amount is None:
                self.add_error("membership", "Esta membresía anterior no tiene importe calculado. Si está pendiente, edítala y confirma su plan y meses.")
            else:
                data["amount"] = membership.agreed_amount
        return data
