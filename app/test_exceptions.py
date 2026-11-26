from unittest.mock import patch

from django.contrib.auth.models import User
from django.db import OperationalError
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .models import Course, Enrollment, Profile


@override_settings(DEBUG=False)
class ExceptionTests(TestCase):
    def test_missing_course_returns_404(self):
        url = reverse("course_detail", args=[999999])
        with self.assertLogs("django.request", "WARNING") as logs:
            response = self.client.get(url)
        self.assertContains(response, "Страница не найдена", status_code=404)
        self.assertTemplateUsed(response, "404.html")
        self.assertIn(url, "\n".join(logs.output))

    def test_course_owner_cannot_enroll(self):
        owner = User.objects.create_user("teacher")
        course = Course.objects.create(title="Учебный курс", teacher=owner, is_published=True)
        self.client.force_login(owner)
        url = reverse("enroll", args=[course.pk])
        with self.assertLogs("django.request", "WARNING") as logs:
            response = self.client.post(url)
        self.assertContains(response, "Доступ запрещён", status_code=403)
        self.assertTemplateUsed(response, "403.html")
        self.assertFalse(Enrollment.objects.filter(course=course).exists())
        self.assertIn(url, "\n".join(logs.output))

    def test_invalid_registration_preserves_fields_and_creates_nothing(self):
        User.objects.create_user("taken_name", "taken@example.test")
        valid = {
            "username": "new_student",
            "email": "new@example.test",
            "password1": "An-Untestable*Pass95",
            "password2": "An-Untestable*Pass95",
        }
        cases = [
            ("username", "", "required", "Заполните это поле."),
            ("username", "ab", "min_length", "Введите не менее 3 символов"),
            ("username", "TAKEN_NAME", "unique", "Придумайте другое имя"),
            ("email", "invalid-email", "invalid", "Введите корректный адрес почты."),
            ("email", "TAKEN@EXAMPLE.TEST", "duplicate_email", "Введите другой адрес"),
            ("password2", "other-phrase", "password_mismatch", "Пароли не совпадают. Повторите ввод."),
        ]
        for field, value, code, hint in cases:
            with self.subTest(code=code):
                data = {**valid, field: value}
                self.assert_invalid_registration(data, field, code, hint)

        data = {**valid, "password1": valid["username"], "password2": valid["username"]}
        self.assert_invalid_registration(data, "password2", "password_matches_username", "Придумайте другой пароль")
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(Profile.objects.count(), 1)

    def assert_invalid_registration(self, data, field, code, hint):
        with self.assertLogs("app.views", "WARNING") as logs:
            response = self.client.post(reverse("register"), data)
        self.assertContains(response, hint)
        self.assertContains(response, f'id="id_{field}_error"')
        form = response.context["form"]
        self.assertTrue(form.has_error(field, code))
        self.assertEqual(form["username"].value(), data["username"])
        self.assertEqual(form["email"].value(), data["email"])
        self.assertNotContains(response, f'name="password1" value="')
        self.assertNotContains(response, f'name="password2" value="')
        self.assertIn(code, "\n".join(logs.output))
        self.assertNotIn("@", "\n".join(logs.output))

    def test_database_failure_during_registration_rolls_back(self):
        username = "rollback_student"

        def fail_creating_profile(**kwargs):
            self.assertTrue(User.objects.filter(username=username).exists())
            raise OperationalError("Контрольный сбой при создании профиля")

        client = Client(raise_request_exception=False)
        with (
            patch("app.signals.Profile.objects.get_or_create", side_effect=fail_creating_profile),
            self.assertLogs("django.request", "ERROR") as logs,
        ):
            response = client.post(reverse("register"), {
                "username": username,
                "email": "rollback@example.test",
                "password1": "An-Untestable*Pass95",
                "password2": "An-Untestable*Pass95",
            })
        self.assertContains(response, "Внутренняя ошибка сервера", status_code=500)
        self.assertTemplateUsed(response, "500.html")
        self.assertNotContains(response, "OperationalError", status_code=500)
        self.assertEqual((User.objects.count(), Profile.objects.count()), (0, 0))
        self.assertIn("Контрольный сбой", "\n".join(logs.output))

    def test_empty_dashboard_shows_zeroes(self):
        with self.assertLogs("app.views", "INFO") as logs:
            response = self.client.get(reverse("home"))
        self.assertContains(response, "Курсов пока нет")
        self.assertEqual(response.context["numbers"], {
            "courses": 0, "categories": 0, "students": 0, "teachers": 0,
        })
        self.assertIn("home.empty_courses", "\n".join(logs.output))
