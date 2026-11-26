from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views
from .forms import SiteLoginForm

urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
    path("catalog/", views.catalog, name="catalog"),
    path("search/", views.search, name="search"),
    path("api/search/", views.search_api, name="search_api"),
    path("course/<int:pk>/", views.course_detail, name="course_detail"),
    path("course/<int:pk>/enroll/", views.enroll, name="enroll"),
    path("accounts/register/", views.register, name="register"),
    path("accounts/login/", auth_views.LoginView.as_view(authentication_form=SiteLoginForm), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path(
        "accounts/password_change/",
        views.ProfilePasswordChangeView.as_view(
            template_name="registration/password_change.html",
            success_url=reverse_lazy("profile"),
        ),
        name="password_change",
    ),
    path("profile/", views.profile, name="profile"),
]
