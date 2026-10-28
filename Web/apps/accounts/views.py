from django.contrib.auth import views as auth_views
from django.shortcuts import redirect


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard:home")
    return auth_views.LoginView.as_view(
        template_name="accounts/login.html",
        redirect_authenticated_user=True,
    )(request)
