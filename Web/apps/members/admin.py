from django.contrib import admin
from .models import (
    ClassReservation, ClassSession, Complaint, FitnessClass, GymAttendance,
    Instructor, Membership, MonthlyAppUsage, Payment, Plan, PlanChange, Socio,
)


@admin.register(Socio)
class SocioAdmin(admin.ModelAdmin):
    list_display = ("dni", "first_name", "last_name", "status", "joined_on", "deleted_at")
    list_filter = ("status", "deleted_at")
    search_fields = ("dni", "first_name", "last_name", "email")

    def delete_model(self, request, obj):
        obj.soft_delete(request.user)

    def delete_queryset(self, request, queryset):
        for socio in queryset.iterator():
            socio.soft_delete(request.user)


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ("name", "target_months", "is_active")
    list_filter = ("is_active",)


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ("socio", "plan", "start_date", "end_date", "status")
    list_filter = ("plan", "status")
    search_fields = ("socio__dni", "socio__first_name", "socio__last_name")


@admin.register(PlanChange)
class PlanChangeAdmin(admin.ModelAdmin):
    list_display = ("socio", "previous_membership", "new_membership", "authorized_by", "effective_on")
    list_filter = ("effective_on",)
    search_fields = ("socio__dni", "authorized_by__email")
    readonly_fields = ("authorized_at",)


@admin.register(GymAttendance)
class GymAttendanceAdmin(admin.ModelAdmin):
    list_display = ("socio", "checked_in_at", "recorded_by", "source")
    list_filter = ("source", "checked_in_at")
    search_fields = ("socio__dni", "socio__first_name", "socio__last_name")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("socio", "paid_on", "amount", "status", "recorded_by")
    list_filter = ("status", "paid_on")
    search_fields = ("socio__dni", "socio__first_name", "socio__last_name")


@admin.register(FitnessClass)
class FitnessClassAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name",)


@admin.register(Instructor)
class InstructorAdmin(admin.ModelAdmin):
    list_display = ("dni", "first_name", "last_name", "email", "phone", "is_active")
    list_filter = ("is_active",)
    search_fields = ("dni", "first_name", "last_name", "email")


@admin.register(ClassSession)
class ClassSessionAdmin(admin.ModelAdmin):
    list_display = ("fitness_class", "instructor", "starts_at", "capacity", "status")
    list_filter = ("status", "starts_at")
    search_fields = ("fitness_class__name", "instructor__first_name", "instructor__last_name")


@admin.register(ClassReservation)
class ClassReservationAdmin(admin.ModelAdmin):
    list_display = ("socio", "session", "reserved_at", "status")
    list_filter = ("status", "reserved_at")
    search_fields = ("socio__dni", "socio__first_name", "socio__last_name")


@admin.register(MonthlyAppUsage)
class MonthlyAppUsageAdmin(admin.ModelAdmin):
    list_display = ("socio", "period", "usage_count", "recorded_by")
    list_filter = ("period",)
    search_fields = ("socio__dni", "socio__first_name", "socio__last_name")


@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):
    list_display = ("socio", "created_at", "status", "recorded_by")
    list_filter = ("status", "created_at")
    search_fields = ("socio__dni", "socio__first_name", "socio__last_name", "description")
