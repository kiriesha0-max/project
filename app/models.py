from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.storage import FileSystemStorage
from django.core.validators import FileExtensionValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from PIL import Image


def img_storage():
    """Хранилище сохраняет существующие имена обложек."""
    return FileSystemStorage(
        location=settings.COURSE_COVERS_ROOT.parent,
        base_url=settings.COURSE_IMAGES_URL,
    )


def validate_image_size(f):
    if f.size > 2 * 1024 * 1024:
        raise ValidationError(
            "Размер изображения не должен превышать 2 МБ. Уменьшите файл и загрузите его снова.",
            code="image_too_large",
        )


IMAGE_FORMATS = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}


def validate_image_format(upload):
    if getattr(upload, "_committed", False):
        return
    suffixes = Path(upload.name).suffixes
    if len(suffixes) != 1 or suffixes[0].lower() not in IMAGE_FORMATS:
        raise ValidationError(
            "У изображения должно быть одно допустимое расширение. Выберите файл JPG, PNG или WEBP.",
            code="image_extension",
        )

    position = upload.tell()
    try:
        upload.seek(0)
        with Image.open(upload) as image:
            actual_format = image.format
            image.verify()
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ValidationError(
            "Файл не является допустимым изображением. Выберите изображение JPG, PNG или WEBP.",
            code="image_unreadable",
        ) from exc
    finally:
        upload.seek(position)

    if actual_format != IMAGE_FORMATS[suffixes[0].lower()]:
        raise ValidationError(
            "Формат изображения не соответствует расширению файла. Сохраните изображение в нужном формате.",
            code="image_format_mismatch",
        )


IMAGE_VALIDATORS = [
    FileExtensionValidator(["jpg", "jpeg", "png", "webp"], message="Допустимые форматы: JPG, PNG, WEBP."),
    validate_image_size,
    validate_image_format,
]


class Profile(models.Model):
    ROLE_STUDENT = "student"
    ROLE_TEACHER = "teacher"
    ROLES = [(ROLE_STUDENT, "Студент"), (ROLE_TEACHER, "Преподаватель")]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField("Роль", max_length=10, choices=ROLES, default=ROLE_STUDENT)
    avatar = models.ImageField("Аватар", upload_to="avatars/", blank=True, validators=IMAGE_VALIDATORS)

    class Meta:
        verbose_name = "профиль"
        verbose_name_plural = "профили"

    def __str__(self):
        return f"{self.user} ({self.get_role_display()})"


class Category(models.Model):
    name = models.CharField("Название", max_length=80, unique=True)
    slug = models.SlugField("Слаг", unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "категория"
        verbose_name_plural = "категории"

    def __str__(self):
        return self.name


class Course(models.Model):
    LEVELS = [
        ("beginner", "Начальный"),
        ("intermediate", "Средний"),
        ("advanced", "Продвинутый"),
    ]

    title = models.CharField("Название", max_length=200)
    description = models.TextField("Описание")
    teacher = models.ForeignKey(User, on_delete=models.CASCADE, related_name="courses", verbose_name="Преподаватель")
    categories = models.ManyToManyField(Category, related_name="courses", verbose_name="Категории")
    level = models.CharField("Уровень", max_length=12, choices=LEVELS, default="beginner")
    price = models.DecimalField("Цена, ₽", max_digits=8, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    duration_hours = models.PositiveSmallIntegerField("Длительность, ч", default=1, validators=[MinValueValidator(1)])
    cover = models.ImageField("Обложка", upload_to="covers/", storage=img_storage, blank=True,
                              validators=IMAGE_VALIDATORS)
    is_published = models.BooleanField("Опубликован", default=False)
    created_at = models.DateTimeField("Создан", auto_now_add=True)
    search_text = models.TextField(editable=False, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "курс"
        verbose_name_plural = "курсы"

    def save(self, *args, **kwargs):
        self.search_text = f"{self.title} {self.description}".lower()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("course_detail", args=[self.pk])


class Module(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="modules", verbose_name="Курс")
    title = models.CharField("Название", max_length=200)
    order = models.PositiveSmallIntegerField("Порядок", default=1)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "модуль"
        verbose_name_plural = "модули"

    def __str__(self):
        return f"{self.course}: {self.title}"


class Lesson(models.Model):
    module = models.ForeignKey(Module, on_delete=models.CASCADE, related_name="lessons", verbose_name="Модуль")
    title = models.CharField("Название", max_length=200)
    content = models.TextField("Текст урока")
    order = models.PositiveSmallIntegerField("Порядок", default=1)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "урок"
        verbose_name_plural = "уроки"

    def __str__(self):
        return self.title

    @property
    def course(self):
        return self.module.course


class Enrollment(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="enrollments", verbose_name="Студент")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="enrollments", verbose_name="Курс")
    enrolled_at = models.DateTimeField("Дата записи", auto_now_add=True)

    class Meta:
        ordering = ["-enrolled_at"]
        unique_together = [("user", "course")]
        verbose_name = "запись на курс"
        verbose_name_plural = "записи на курсы"

    def __str__(self):
        return f"{self.user} → {self.course}"


class LoginAttempt(models.Model):
    key = models.CharField(max_length=64, primary_key=True)
    window_started = models.DateTimeField()
    count = models.PositiveSmallIntegerField(default=0)
