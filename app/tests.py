from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Category, Course, Enrollment, Lesson, Module


def make_course(teacher, title="Курс", published=True):
    course = Course.objects.create(title=title, description="Описание курса для проверки", teacher=teacher, is_published=published)
    module = Module.objects.create(course=course, title="Модуль", order=1)
    Lesson.objects.create(module=module, title="Урок 1", content="Текст", order=1)
    return course


class SiteTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user("t", "t@x.ru", "pass12345")
        self.student = User.objects.create_user("s", "s@x.ru", "pass12345")
        self.course = make_course(self.teacher)

    def test_public_pages(self):
        for name in ["home", "catalog", "search", "about", "login", "register"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)
        self.assertEqual(self.client.get(reverse("course_detail", args=[self.course.pk])).status_code, 200)

    def test_profile_requires_login(self):
        self.assertEqual(self.client.get(reverse("profile")).status_code, 302)
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse("profile")).status_code, 200)

    def test_enroll(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse("enroll", args=[self.course.pk])).status_code, 405)
        self.client.post(reverse("enroll", args=[self.course.pk]))
        self.assertTrue(Enrollment.objects.filter(user=self.student, course=self.course).exists())

    def test_catalog_pagination_keeps_filters(self):
        cat = Category.objects.create(name="Тест", slug="test")
        for i in range(25):
            make_course(self.teacher, title=f"Python курс {i}").categories.add(cat)
        r = self.client.get(reverse("catalog"), {"q": "python", "category": "test", "sort": "title"})
        self.assertEqual(len(r.context["page_obj"]), 20)
        self.assertContains(r, "category=test")
        r2 = self.client.get(reverse("catalog"), {"q": "PYTHON", "category": "test", "sort": "title", "page": 2})
        self.assertEqual(len(r2.context["page_obj"]), 5)

    def test_unpublished_hidden(self):
        hidden = make_course(self.teacher, title="Скрытый", published=False)
        self.assertEqual(self.client.get(reverse("course_detail", args=[hidden.pk])).status_code, 404)

    def test_search_api_json(self):
        r = self.client.get(reverse("search_api"), {"q": "курс"})
        self.assertEqual(r.json()["results"][0]["title"], "Курс")

    def test_register_creates_user(self):
        r = self.client.post(reverse("register"), {"username": "newuser", "email": "n@x.ru", "password1": "Str0ng!pass77", "password2": "Str0ng!pass77"})
        self.assertRedirects(r, reverse("profile"))
