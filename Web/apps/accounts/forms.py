from django.contrib.auth.forms import UserChangeForm, UserCreationForm
from .models import StaffUser


class StaffUserCreationForm(UserCreationForm):
    class Meta:
        model = StaffUser
        fields = ("email", "first_name", "last_name", "role")


class StaffUserChangeForm(UserChangeForm):
    class Meta:
        model = StaffUser
        fields = ("email", "first_name", "last_name", "role")
