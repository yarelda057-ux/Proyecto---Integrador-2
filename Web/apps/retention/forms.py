from django import forms
from apps.members.models import Socio
from .models import RetentionAction


class RetentionActionForm(forms.ModelForm):
    class Meta:
        model = RetentionAction
        fields = ("socio", "action_type", "result", "note", "next_follow_up")
        widgets = {
            "socio": forms.Select(attrs={"class": "control"}),
            "action_type": forms.Select(attrs={"class": "control"}),
            "result": forms.Select(attrs={"class": "control"}),
            "note": forms.Textarea(attrs={"class": "control", "rows": 4, "placeholder": "Anota el resumen del contacto o el acuerdo."}),
            "next_follow_up": forms.DateInput(attrs={"class": "control", "type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["socio"].queryset = Socio.activos.order_by("last_name", "first_name")
