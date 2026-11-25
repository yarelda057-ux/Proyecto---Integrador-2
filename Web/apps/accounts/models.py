from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.db import models


class StaffUserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("El correo institucional es obligatorio.")
        user = self.model(email=self.normalize_email(email).lower(), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("role", StaffUser.Role.ADMIN)
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError("La cuenta administradora debe tener permisos de superusuario.")
        return self.create_user(email, password, **extra_fields)


class StaffUser(AbstractUser):
    class Role(models.TextChoices):
        RECEPTION = "reception", "Recepción"
        OPERATIONS = "operations", "Operaciones"
        RETENTION = "retention", "Retención y Customer Success"
        ADMIN = "admin", "Administrador"

    username = None
    email = models.EmailField("correo institucional", unique=True)
    role = models.CharField("rol", max_length=20, choices=Role.choices, default=Role.RETENTION)
    phone = models.CharField("teléfono", max_length=20, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = StaffUserManager()

    class Meta:
        verbose_name = "personal"
        verbose_name_plural = "personal"

    def __str__(self):
        return self.get_full_name() or self.email
