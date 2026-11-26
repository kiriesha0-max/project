import logging

from django.contrib import admin

from .forms import SiteAdminLoginForm
from .models import Category, Course, Enrollment, Lesson, Module, Profile


admin.site.login_form = SiteAdminLoginForm
logger = logging.getLogger(__name__)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "role")
    list_filter = ("role",)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("title", "teacher", "level", "price", "is_published", "created_at")
    list_filter = ("is_published", "level", "categories")
    search_fields = ("title", "description")
    actions = ["publish"]

    def render_change_form(self, request, context, add=False, change=False, form_url="", obj=None):
        errors = context["adminform"].form.errors.as_data().get("cover")
        if errors:
            logger.warning("course.cover_invalid codes=%s", [error.code for error in errors])
        return super().render_change_form(request, context, add, change, form_url, obj)

    @admin.action(description="Опубликовать выбранные курсы")
    def publish(self, request, queryset):
        queryset.update(is_published=True)


@admin.register(Module)
class ModuleAdmin(admin.ModelAdmin):
    list_display = ("title", "course", "order")
    list_filter = ("course",)


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ("title", "module", "order")
    search_fields = ("title",)


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("user", "course", "enrolled_at")
    list_filter = ("course",)
