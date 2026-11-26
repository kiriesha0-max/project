import random
from io import BytesIO

from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from app.models import Category, Course, Enrollment, Lesson, Module, Profile, img_storage

CATALOG = {
    ("python", "Python и автоматизация"): ["Python с нуля", "Python для автоматизации рутины"],
    ("web", "Веб-разработка"): ["HTML и CSS: адаптивная вёрстка", "Django: сайт с серверной частью"],
    ("data", "Данные и аналитика"): ["SQL для аналитиков", "Анализ данных в pandas"],
    ("design", "Дизайн"): ["Основы UX/UI-дизайна", "Работа в Figma"],
    ("languages", "Иностранные языки"): ["Английский для IT", "Подготовка к IELTS"],
    ("marketing", "Маркетинг"): ["Основы интернет-маркетинга", "SEO-продвижение сайтов"],
}
EXTRA_CATALOG = {
    "python": ["Функции в Python", "Тестирование кода на Python", "Обработка файлов в Python"],
    "web": ["Доступная HTML-разметка", "Основы JavaScript", "Формы и шаблоны Django"],
    "data": ["Сводные таблицы", "Визуализация данных", "Оконные функции SQL"],
    "design": ["Цвет и типографика", "Прототипирование в Figma", "Введение в дизайн-системы"],
    "languages": ["Деловой английский", "Английский для собеседований", "Английский для презентаций"],
    "marketing": ["Контент-стратегия", "Основы веб-аналитики", "Планирование рекламной кампании"],
}
LEVELS = ["beginner", "intermediate", "advanced"]
PRICES = [0, 990, 1490, 1990, 2990, 4990]
MODULES = ["Введение и основы", "Ключевые инструменты", "Практика и проект"]
LESSONS = ["Знакомство с темой", "Базовые понятия", "Первые шаги", "Разбор примера", "Типичные ошибки",
           "Практическое задание", "Работа с инструментами", "Итоги модуля", "Мини-проект"]
TEACHERS = [("Анна", "Соколова"), ("Игорь", "Петров"), ("Мария", "Кузнецова"), ("Дмитрий", "Орлов")]
STUDENTS = ["Алексей", "Борис", "Виктория", "Галина", "Денис", "Елена", "Захар", "Ирина", "Кирилл", "Лариса", "Максим", "Наталья"]


def make_cover(idx):
    from PIL import Image, ImageDraw
    rnd = random.Random(idx)
    c1 = tuple(rnd.randint(20, 90) for _ in range(3))
    c2 = (rnd.randint(30, 90), rnd.randint(120, 200), rnd.randint(170, 240))
    img = Image.new("RGB", (640, 360), c1)
    draw = ImageDraw.Draw(img)
    for y in range(360):
        t = y / 359
        draw.line([(0, y), (640, y)], fill=tuple(int(c1[i] * (1 - t) + c2[i] * t) for i in range(3)))
    for _ in range(6):
        r, x, y = rnd.randint(30, 110), rnd.randint(0, 640), rnd.randint(0, 360)
        draw.ellipse([x - r, y - r, x + r, y + r], outline=(255, 255, 255), width=3)
    buf = BytesIO()
    img.save(buf, "JPEG", quality=80, optimize=True)
    return ContentFile(buf.getvalue())


def extend_catalog(teachers):
    added = 0
    for index, (slug, titles) in enumerate(EXTRA_CATALOG.items()):
        category = Category.objects.get(slug=slug)
        for title in titles:
            course, created = Course.objects.get_or_create(
                title=title,
                defaults={
                    "description": f"Вводный курс «{title}». В программе краткая теория, примеры и практическое задание.",
                    "teacher": teachers[index % len(teachers)],
                    "level": "beginner",
                    "duration_hours": 6,
                    "is_published": False,
                },
            )
            if created:
                course.categories.add(category)
                added += 1
    return added


class Command(BaseCommand):
    help = "Загружает демонстрационные данные"

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="удалить демо-данные и создать заново")
        parser.add_argument("--extend", action="store_true", help="добавить 18 черновиков к существующему демокаталогу")

    @transaction.atomic
    def handle(self, *args, **opts):
        if opts["reset"]:
            storage = img_storage()
            if storage.exists("covers"):
                for name in storage.listdir("covers")[1]:
                    storage.delete(f"covers/{name}")
            Course.objects.all().delete()
            Category.objects.all().delete()
            User.objects.filter(username__regex=r"^(teacher|student)\d+$").delete()
        if Course.objects.exists():
            if opts["extend"]:
                teachers = list(User.objects.filter(username__in=[f"teacher{i}" for i in range(1, 5)]).order_by("username"))
                if not teachers or Category.objects.filter(slug__in=EXTRA_CATALOG).count() != len(EXTRA_CATALOG):
                    raise CommandError("Для расширения нужен исходный демокаталог с преподавателями и категориями.")
                self.stdout.write(f"Добавлено курсов: {extend_catalog(teachers)}. Всего: {Course.objects.count()}.")
            else:
                self.stdout.write("Курсы уже есть. Для дополнения: seed_demo --extend")
            return
        rnd = random.Random(5)

        teachers = []
        for i, (first, last) in enumerate(TEACHERS, 1):
            u = User.objects.create_user(f"teacher{i}", f"teacher{i}@lektoriy.local", first_name=first, last_name=last)
            Profile.objects.filter(user=u).update(role="teacher")
            teachers.append(u)
        students = [
            User.objects.create_user(f"student{i}", f"student{i}@lektoriy.local", first_name=name)
            for i, name in enumerate(STUDENTS, 1)
        ]

        courses, idx = [], 0
        for (slug, cat_name), titles in CATALOG.items():
            category = Category.objects.create(name=cat_name, slug=slug)
            for title in titles:
                idx += 1
                course = Course.objects.create(
                    title=title,
                    description=(f"Курс «{title}» рассчитан на последовательное изучение: три модуля, в каждом короткие уроки.\n\n"
                                 f"Подходит для самостоятельной работы в удобном темпе."),
                    teacher=teachers[idx % len(teachers)],
                    level=LEVELS[idx % 3],
                    price=PRICES[idx % len(PRICES)],
                    duration_hours=rnd.randint(6, 40),
                    is_published=True,
                )
                course.categories.add(category)
                course.cover.save(f"covers_{idx}.jpg", make_cover(idx), save=True)
                for m_idx, m_title in enumerate(MODULES, 1):
                    module = Module.objects.create(course=course, title=m_title, order=m_idx)
                    for l_idx in range(1, 4):
                        l_title = LESSONS[(m_idx - 1) * 3 + l_idx - 1]
                        Lesson.objects.create(
                            module=module, title=l_title, order=l_idx,
                            content=(f"В этом уроке разбирается тема «{l_title}» курса «{title}».\n\n"
                                     f"Сначала рассматриваются основные понятия, затем пошаговый пример и типичные ошибки.\n\n"
                                     f"Закрепите материал заданием в конце урока."),
                        )
                courses.append(course)

        extend_catalog(teachers)

        for student in students:
            for course in rnd.sample(courses, 6):
                Enrollment.objects.create(user=student, course=course)

        self.stdout.write(self.style.SUCCESS(
            f"Готово: курсов {Course.objects.count()}, студентов {len(students)}, записей {Enrollment.objects.count()}.\n"
            "Для входа создайте администратора командой createsuperuser или назначьте пароль через changepassword."
        ))
