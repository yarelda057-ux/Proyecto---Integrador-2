from django.conf import settings
from django.core.validators import RegexValidator, MinValueValidator
from decimal import Decimal
from django.db import models
from django.db.models import F, Q
from django.utils import timezone


dni_validator = RegexValidator(r"^\d{8}$", "El DNI debe contener exactamente 8 dígitos.")


class ActiveSocioManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(deleted_at__isnull=True)


class Socio(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Activo"
        INACTIVE = "inactive", "Inactivo"

    class Gender(models.TextChoices):
        FEMALE = "F", "Femenino"
        MALE = "M", "Masculino"
        OTHER = "O", "Otro"
        UNSPECIFIED = "N", "Prefiere no especificar"

    dni = models.CharField("DNI", max_length=8, unique=True, null=True, blank=False, validators=[dni_validator])
    first_name = models.CharField("nombres", max_length=100)
    last_name = models.CharField("apellidos", max_length=100)
    email = models.EmailField("correo", blank=True)
    phone = models.CharField("teléfono", max_length=20, blank=True)
    date_of_birth = models.DateField("fecha de nacimiento", null=True, blank=False)
    gender = models.CharField("género", max_length=1, choices=Gender.choices, blank=False)
    status = models.CharField("estado del socio", max_length=8, choices=Status.choices, default=Status.ACTIVE)
    joined_on = models.DateField("fecha de afiliación")
    registered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="registered_members",
    )
    created_at = models.DateTimeField("creado", auto_now_add=True)
    deleted_at = models.DateTimeField("eliminado", null=True, blank=True)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="deleted_members",
    )

    objects = models.Manager()
    activos = ActiveSocioManager()

    class Meta:
        ordering = ("last_name", "first_name")
        verbose_name = "socio"
        verbose_name_plural = "socios"

    def __str__(self):
        return f"{self.dni or 'DNI pendiente'} · {self.first_name} {self.last_name}"

    def soft_delete(self, user=None):
        self.deleted_at = timezone.now()
        self.deleted_by = user
        self.save(update_fields=("deleted_at", "deleted_by"))


class Plan(models.Model):
    name = models.CharField("nombre", max_length=30, unique=True)
    monthly_price = models.DecimalField("costo mensual", max_digits=10, decimal_places=2, null=True, blank=False, validators=[MinValueValidator(Decimal("0.01"))])
    target_months = models.PositiveSmallIntegerField("meta de permanencia en meses")
    is_active = models.BooleanField("activo", default=True)

    class Meta:
        ordering = ("target_months",)
        verbose_name = "plan"
        verbose_name_plural = "planes"

    def __str__(self):
        return self.name


class Membership(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pendiente de pago"
        PREPAID = "prepaid", "Pagada · inicio futuro"
        ACTIVE = "active", "Vigente"
        EXPIRED = "expired", "Vencida"
        FROZEN = "frozen", "Congelada"
        CANCELLED = "cancelled", "Cancelada"

    socio = models.ForeignKey(Socio, on_delete=models.PROTECT, related_name="memberships")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="memberships")
    agreed_amount = models.DecimalField("importe del período", max_digits=12, decimal_places=2, null=True, blank=True)
    start_date = models.DateField("fecha de inicio")
    end_date = models.DateField("fecha de vencimiento", null=True, blank=True)
    status = models.CharField("estado", max_length=10, choices=Status.choices, default=Status.PENDING)
    registered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="registered_memberships",
    )
    created_at = models.DateTimeField("creada", auto_now_add=True)

    class Meta:
        ordering = ("-start_date",)
        constraints = [
            models.UniqueConstraint(fields=("socio", "start_date"), name="unique_member_membership_start"),
            models.CheckConstraint(
                condition=Q(end_date__isnull=True) | Q(end_date__gte=F("start_date")),
                name="membership_end_after_start",
            ),
            models.UniqueConstraint(
                fields=("socio",),
                condition=Q(status__in=("active", "frozen")),
                name="one_current_membership_per_member",
            ),
        ]
        indexes = [models.Index(fields=("socio", "-start_date"), name="member_membership_date_idx")]
        verbose_name = "membresía"
        verbose_name_plural = "membresías"

    def __str__(self):
        return f"{self.socio} · {self.plan.name} · {self.start_date}"


class PlanChange(models.Model):
    socio = models.ForeignKey(Socio, on_delete=models.PROTECT, related_name="plan_changes")
    previous_membership = models.ForeignKey(
        Membership, on_delete=models.PROTECT, related_name="changes_from", null=True, blank=True
    )
    new_membership = models.ForeignKey(
        Membership, on_delete=models.PROTECT, related_name="changes_to"
    )
    authorized_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="authorized_plan_changes"
    )
    authorized_at = models.DateTimeField("fecha de autorización", auto_now_add=True)
    effective_on = models.DateField("fecha efectiva")
    reason = models.TextField("motivo", blank=True)

    class Meta:
        ordering = ("-authorized_at",)
        verbose_name = "cambio de plan"
        verbose_name_plural = "cambios de plan"

    def __str__(self):
        return f"{self.socio} · cambio autorizado {self.authorized_at:%Y-%m-%d}"


class GymAttendance(models.Model):
    correction_reason = models.TextField("motivo de corrección", blank=True)
    corrected_at = models.DateTimeField("fecha de carga excepcional", null=True, blank=True, editable=False)

    socio = models.ForeignKey(Socio, on_delete=models.PROTECT, related_name="attendances")
    checked_in_at = models.DateTimeField("fecha y hora de ingreso", db_index=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="recorded_attendances",
    )
    source = models.CharField("origen", max_length=20, default="manual")

    class Meta:
        ordering = ("-checked_in_at",)
        indexes = [models.Index(fields=("socio", "-checked_in_at"), name="attendance_member_date_idx")]
        verbose_name = "asistencia"
        verbose_name_plural = "asistencias"


class Payment(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pendiente"
        PAID = "paid", "Pagado"
        REJECTED = "rejected", "Rechazado"
        REFUNDED = "refunded", "Reembolsado"

    socio = models.ForeignKey(Socio, on_delete=models.PROTECT, related_name="payments")
    membership = models.ForeignKey(Membership, on_delete=models.PROTECT, related_name="payments", null=True, blank=True)
    paid_on = models.DateField("fecha del pago")
    amount = models.DecimalField("monto", max_digits=10, decimal_places=2)
    status = models.CharField("estado", max_length=10, choices=Status.choices)
    rejection_reason = models.CharField("motivo de rechazo", max_length=200, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="recorded_payments",
    )

    class Meta:
        ordering = ("-paid_on",)
        indexes = [models.Index(fields=("socio", "-paid_on"), name="payment_member_date_idx")]
        verbose_name = "pago"
        verbose_name_plural = "pagos"


class FitnessClass(models.Model):
    name = models.CharField("nombre", max_length=100, unique=True)
    description = models.TextField("descripción", blank=True)
    is_active = models.BooleanField("activa", default=True)

    class Meta:
        ordering = ("name",)
        verbose_name = "clase"
        verbose_name_plural = "clases"

    def __str__(self):
        return self.name


class Instructor(models.Model):
    dni = models.CharField("DNI", max_length=8, unique=True, null=True, blank=False, validators=[dni_validator])
    first_name = models.CharField("nombres", max_length=100)
    last_name = models.CharField("apellidos", max_length=100)
    email = models.EmailField("correo", blank=True)
    phone = models.CharField("teléfono", max_length=20, blank=True)
    is_active = models.BooleanField("activo", default=True)

    class Meta:
        ordering = ("last_name", "first_name")
        verbose_name = "instructor"
        verbose_name_plural = "instructores"

    def __str__(self):
        return f"{self.first_name} {self.last_name}"


class ClassSession(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Programada"
        COMPLETED = "completed", "Finalizada"
        CANCELLED = "cancelled", "Cancelada"

    fitness_class = models.ForeignKey(FitnessClass, on_delete=models.PROTECT, related_name="sessions")
    instructor = models.ForeignKey(Instructor, on_delete=models.PROTECT, related_name="sessions")
    starts_at = models.DateTimeField("inicio")
    ends_at = models.DateTimeField("fin")
    capacity = models.PositiveSmallIntegerField("aforo")
    status = models.CharField("estado", max_length=10, choices=Status.choices, default=Status.SCHEDULED)

    class Meta:
        ordering = ("starts_at",)
        constraints = [models.CheckConstraint(condition=Q(ends_at__gt=F("starts_at")), name="class_session_end_after_start")]
        indexes = [models.Index(fields=("starts_at", "status"), name="class_session_start_status_idx")]
        verbose_name = "sesión de clase"
        verbose_name_plural = "sesiones de clase"

    def __str__(self):
        local_start = timezone.localtime(self.starts_at) if timezone.is_aware(self.starts_at) else self.starts_at
        return f"{self.fitness_class.name} · {local_start:%Y-%m-%d %H:%M}"


class ClassReservation(models.Model):
    class Status(models.TextChoices):
        RESERVED = "reserved", "Reservada"
        ATTENDED = "attended", "Asistió"
        NO_SHOW = "no_show", "No asistió"
        CANCELLED = "cancelled", "Cancelada"

    socio = models.ForeignKey(Socio, on_delete=models.PROTECT, related_name="class_reservations")
    session = models.ForeignKey(ClassSession, on_delete=models.PROTECT, related_name="reservations")
    reserved_at = models.DateTimeField("fecha de reserva", auto_now_add=True)
    status = models.CharField("estado", max_length=10, choices=Status.choices, default=Status.RESERVED)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="recorded_class_reservations",
    )

    class Meta:
        constraints = [models.UniqueConstraint(fields=("socio", "session"), name="unique_member_class_reservation")]
        indexes = [models.Index(fields=("socio", "reserved_at"), name="reservation_member_date_idx")]
        verbose_name = "reserva de clase"
        verbose_name_plural = "reservas de clase"


class MonthlyAppUsage(models.Model):
    socio = models.ForeignKey(Socio, on_delete=models.PROTECT, related_name="monthly_app_usage")
    period = models.DateField("mes informado")
    usage_count = models.PositiveSmallIntegerField("usos de la aplicación")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="recorded_app_usage",
    )
    recorded_at = models.DateTimeField("registrado", auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("socio", "period"), name="unique_member_app_usage_period")]
        ordering = ("-period",)
        verbose_name = "uso mensual de app"
        verbose_name_plural = "usos mensuales de app"


class Complaint(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Abierto"
        IN_PROGRESS = "in_progress", "En atención"
        RESOLVED = "resolved", "Resuelto"

    socio = models.ForeignKey(Socio, on_delete=models.PROTECT, related_name="complaints")
    created_at = models.DateTimeField("fecha del reclamo", db_index=True)
    description = models.TextField("descripción")
    status = models.CharField("estado", max_length=12, choices=Status.choices, default=Status.OPEN)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="recorded_complaints",
    )

    class Meta:
        ordering = ("-created_at",)
        indexes = [models.Index(fields=("socio", "-created_at"), name="complaint_member_date_idx")]
        verbose_name = "reclamo"
        verbose_name_plural = "reclamos"

class DailyAppUsage(models.Model):
    socio = models.ForeignKey(Socio, on_delete=models.PROTECT, related_name="daily_app_usage")
    day = models.DateField("día")
    usage_count = models.PositiveSmallIntegerField("usos de app", default=0)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=("socio","day"), name="unique_member_daily_app")]
        ordering = ("-day",)
