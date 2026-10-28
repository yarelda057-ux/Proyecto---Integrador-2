from django.contrib import admin
from .models import RetentionAction


@admin.register(RetentionAction)
class RetentionActionAdmin(admin.ModelAdmin):
    list_display = ("socio", "action_type", "result", "responsible", "created_at")
    list_filter = ("action_type", "result", "created_at")
    search_fields = ("socio__code", "socio__first_name", "socio__last_name", "responsible__email")
    readonly_fields = ("created_at",)
