import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.views import PasswordChangeView, redirect_to_login
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.formats import number_format
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_POST, require_safe
from django.views.static import serve

from .forms import CatalogFilterForm, RegisterForm
from .models import Category, Course, Enrollment, Lesson, Profile
from .permissions import can_manage

logger = logging.getLogger(__name__)

PAGE_SIZE = 20
SORT_FIELDS = {"new": "-created_at", "title": "title", "price": "price", "popular": "-students"}


def published_courses():
    return (
        Course.objects.filter(is_published=True)
        .select_related("teacher")
        .prefetch_related("categories")
        .annotate(students=Count("enrollments", distinct=True))
    )


def home(request):
    base = published_courses()
    popular = list(base.order_by("-students", "-created_at")[:3])
    latest = base.order_by("-created_at")[:6]
    numbers = {
        "courses": base.count(),
        "categories": Category.objects.count(),
        "students": User.objects.filter(enrollments__isnull=False).distinct().count(),
        "teachers": User.objects.filter(courses__is_published=True).distinct().count(),
    }
    if not numbers["courses"]:
        logger.info("home.empty_courses")
    return render(request, "home.html", {"popular": popular, "latest": latest, "numbers": numbers})


def about(request):
    return render(request, "html/about.html", {"categories": Category.objects.all()})


def _filtered_courses(request):
    form = CatalogFilterForm(request.GET or None)
    qs = published_courses()
    if form.is_bound and form.has_error("q"):
        return form, qs.none()

    data = form.cleaned_data if form.is_bound else {}
    for word in data.get("q", "").lower().split():
        qs = qs.filter(search_text__contains=word)
    if data.get("category"):
        qs = qs.filter(categories=data["category"])
    if data.get("level"):
        qs = qs.filter(level=data["level"])
    if data.get("price") == "free":
        qs = qs.filter(price=0)
    elif data.get("price") == "paid":
        qs = qs.filter(price__gt=0)
    if data.get("teacher"):
        qs = qs.filter(teacher=data["teacher"])
    sort = data.get("sort") or "new"
    return form, qs.order_by(SORT_FIELDS[sort], "-pk")


def _paginate(request, qs):
    page = Paginator(qs, PAGE_SIZE).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return page, params.urlencode()


def catalog(request):
    form, qs = _filtered_courses(request)
    page, querystring = _paginate(request, qs)
    return render(request, "html/catalog.html", {"form": form, "page_obj": page, "querystring": querystring})


def search(request):
    form, qs = _filtered_courses(request)
    page, querystring = _paginate(request, qs)
    q = request.GET.get("q", "").strip()
    return render(request, "html/search.html", {"q": q, "form": form, "page_obj": page, "querystring": querystring})


def search_api(request):
    q = request.GET.get("q", "").strip().lower()
    if len(q) < 2:
        return JsonResponse({"results": []})
    qs = published_courses()
    for word in q.split():
        qs = qs.filter(search_text__contains=word)
    results = []
    for course in qs.order_by("-students")[:6]:
        teacher = course.teacher.get_full_name() or course.teacher.username
        if course.price:
            decimals = 2 if course.price % 1 else 0
            price = f"{number_format(course.price, decimals)} ₽"
        else:
            price = "бесплатно"
        results.append({
            "title": course.title,
            "url": reverse("course_detail", args=[course.pk]),
            "meta": f"{teacher} · {price}",
        })
    return JsonResponse({"results": results})


@require_safe
def course_cover(request, filename):
    courses = Course.objects.filter(cover=f"covers/{filename}")
    if not request.user.is_staff:
        visible = Q(is_published=True)
        if request.user.is_authenticated:
            visible |= Q(teacher_id=request.user.pk)
        courses = courses.filter(visible)
    if not courses.exists():
        raise Http404
    return serve(request, filename, document_root=settings.COURSE_COVERS_ROOT)


def course_detail(request, pk):
    course = get_object_or_404(Course.objects.select_related("teacher").prefetch_related("categories"), pk=pk)
    if not course.is_published and not can_manage(request.user, course):
        raise Http404
    enrollment = None
    if request.user.is_authenticated:
        enrollment = Enrollment.objects.filter(user=request.user, course=course).first()
    modules = course.modules.prefetch_related("lessons")
    return render(request, "html/course_detail.html", {
        "course": course,
        "modules": modules,
        "lessons_total": Lesson.objects.filter(module__course=course).count(),
        "students_count": course.enrollments.count(),
        "enrollment": enrollment,
    })


@require_POST
def enroll(request, pk):
    if not request.user.is_authenticated:
        logger.warning("enroll.login_required course_id=%s", pk)
        messages.info(request, "Войдите, чтобы записаться на курс.")
        return redirect_to_login(reverse("course_detail", args=[pk]))

    course = get_object_or_404(Course, pk=pk, is_published=True)
    if course.teacher_id == request.user.id:
        raise PermissionDenied
    with transaction.atomic():
        _, created = Enrollment.objects.get_or_create(user=request.user, course=course)
    if created:
        messages.success(request, "Вы записаны на курс.")
    else:
        logger.info("enroll.duplicate course_id=%s", pk)
        messages.info(request, "Вы уже записаны на курс.")
    return redirect("course_detail", pk=pk)


@sensitive_post_parameters("password1", "password2")
def register(request):
    if request.user.is_authenticated:
        return redirect("profile")
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                user = form.save()
            login(request, user)
            messages.success(request, "Регистрация прошла успешно.")
            return redirect("profile")
        errors = form.errors.as_data()
        codes = {field: [error.code for error in issues] for field, issues in errors.items()}
        logger.warning("register.invalid codes=%s", codes)
    else:
        form = RegisterForm()
    return render(request, "registration/register.html", {"form": form})


class ProfilePasswordChangeView(PasswordChangeView):
    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Пароль изменён.")
        return response


@login_required
def profile(request):
    profile_obj, _ = Profile.objects.get_or_create(user=request.user)
    enrollments = (
        Enrollment.objects.filter(user=request.user)
        .select_related("course", "course__teacher")
    )
    return render(request, "html/profile.html", {"profile": profile_obj, "enrollments": enrollments})
