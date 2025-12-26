from django.urls import path
from . import views
from django.contrib.auth import views as auth_views

app_name = 'courses'

urlpatterns = [
    path("", views.home, name="home"),
    path("register/", views.register, name="register"),
    path("login/", views.user_login, name="login"),
    path("logout/", views.user_logout, name="logout"),

    path("dashboard/", views.student_dashboard, name="student_dashboard"),
    path("course/<int:id>/", views.course_detail, name="course_detail"),
    path("enroll/<int:id>/", views.enroll_course, name="enroll"),
    path("lecture/<int:lecture_id>/complete/", views.mark_lecture_complete, name="mark_complete"),

    path("pay/<int:course_id>/", views.create_order, name="create_order"),
    path("payment/handler/", views.payment_handler, name="payment_handler"),

     path(
        "password-reset/",
        auth_views.PasswordResetView.as_view(
            template_name="courses/password_reset.html"
        ),
        name="password_reset",
    ),
    path(
        "password-reset/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="courses/password_reset_done.html"
        ),
        name="password_reset_done",
    ),
    path(
        "reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="courses/password_reset_confirm.html"
        ),
        name="password_reset_confirm",
    ),
    path(
        "reset/done/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="courses/password_reset_complete.html"
        ),
        name="password_reset_complete",
    ),
]