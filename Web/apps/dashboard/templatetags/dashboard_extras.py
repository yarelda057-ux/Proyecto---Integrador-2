from django import template

register = template.Library()


@register.filter
def percent(value):
    try:
        return f"{float(value) * 100:.0f}"
    except (TypeError, ValueError):
        return "0"


@register.filter
def risk_label(value):
    return {"high": "Alto", "medium": "Medio", "low": "Bajo"}.get(value, "Sin evaluar")
