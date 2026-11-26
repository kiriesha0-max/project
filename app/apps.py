from django.apps import AppConfig


class CoursesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "app"
    label = "courses"
    verbose_name = "Платформа онлайн-курсов"

    def ready(self):
        from . import signals  # noqa: F401
