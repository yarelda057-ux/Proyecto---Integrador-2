from django.contrib.auth.forms import UserChangeForm, UserCreationForm
from .models import StaffUser


class StaffUserCreationForm(UserCreationForm):
    class Meta:
        model = StaffUser
        fields = ("email", "first_name", "last_name", "phone", "role")


class StaffUserChangeForm(UserChangeForm):
    class Meta:
        model = StaffUser
        fields = ("email", "first_name", "last_name", "phone", "role")


from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

class StaffAccountForm(forms.ModelForm):
    password1 = forms.CharField(label="Contraseña", strip=False, required=False,
        widget=forms.PasswordInput(attrs={"autocomplete":"new-password"}))
    password2 = forms.CharField(label="Confirmar contraseña", strip=False, required=False,
        widget=forms.PasswordInput(attrs={"autocomplete":"new-password"}))

    class Meta:
        model = StaffUser
        fields = ("first_name","last_name","email","phone","role","is_active")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        creating = not self.instance.pk
        self.fields["password1"].required = creating
        self.fields["password2"].required = creating
        if not creating:
            self.fields["password1"].label = "Nueva contraseña"
            self.fields["password1"].help_text = "Deja ambos campos vacíos para conservar la contraseña actual."
        else:
            self.fields["password1"].help_text = "Usa al menos 8 caracteres; evita contraseñas comunes o solo numéricas."

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if StaffUser.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Ya existe una cuenta con este correo.")
        return email

    def clean(self):
        data = super().clean()
        if data.get("password1") != data.get("password2"):
            self.add_error("password2", "Las contraseñas no coinciden.")
        return data

    def _post_clean(self):
        super()._post_clean()
        password = self.cleaned_data.get("password1")
        if password:
            try:
                validate_password(password, self.instance)
            except ValidationError as exc:
                self.add_error("password1", exc)

    def save(self, commit=True):
        user = super().save(commit=False)
        if self.cleaned_data.get("password1"):
            user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user
