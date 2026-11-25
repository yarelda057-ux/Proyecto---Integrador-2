from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .forms import StaffUserChangeForm, StaffUserCreationForm
from .models import StaffUser


@admin.register(StaffUser)
class StaffUserAdmin(UserAdmin):
    form = StaffUserChangeForm
    add_form = StaffUserCreationForm
    ordering = ("email",)
    list_display = ("email", "first_name", "last_name", "phone", "role", "is_active")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Datos del personal", {"fields": ("first_name", "last_name", "phone", "role")}),
        ("Permisos", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Fechas", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "first_name", "last_name", "phone", "role", "password1", "password2")}),
    )
    search_fields = ("email", "first_name", "last_name")
