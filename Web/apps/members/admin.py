from django.contrib import admin
from .models import Socio


@admin.register(Socio)
class SocioAdmin(admin.ModelAdmin):
    list_display = ("code", "first_name", "last_name", "plan", "status", "joined_on")
    list_filter = ("plan", "status")
    search_fields = ("code", "first_name", "last_name", "email")
