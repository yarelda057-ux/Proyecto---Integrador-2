from django.urls import path
from . import views

app_name = "retention"
urlpatterns = [
    path("risk/", views.risk_list, name="risk_list"),
    path("actions/", views.action_list, name="action_list"),
    path("actions/new/", views.action_create, name="action_create"),
]
