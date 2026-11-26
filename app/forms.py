from django import forms
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User
from django.core.validators import MinLengthValidator

from .login_limits import LoginLimitMixin
from .models import Category, Course


class RegisterForm(UserCreationForm):
    email = forms.EmailField(
        label="Электронная почта",
        max_length=254,
        error_messages={"invalid": "Введите корректный адрес почты. Пример: name@example.ru."},
    )
    error_messages = {
        **UserCreationForm.error_messages,
        "password_mismatch": "Пароли не совпадают. Повторите ввод.",
    }

    class Meta:
        model = User
        fields = ("username", "email")
        error_messages = {
            "username": {"unique": "Это имя пользователя уже занято. Придумайте другое имя."},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password1"].widget.attrs["minlength"] = "8"
        username = self.fields["username"]
        username.widget.attrs["minlength"] = "3"
        username.validators.append(MinLengthValidator(3, message="Введите не менее 3 символов."))
        for field in self.fields.values():
            field.error_messages["required"] = "Заполните это поле."

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "Пользователь с такой почтой уже зарегистрирован. Введите другой адрес или войдите в аккаунт.",
                code="duplicate_email",
            )
        return email

    def clean(self):
        data = super().clean()
        username = data.get("username")
        password = data.get("password2")
        if username and password and username.casefold() == password.casefold():
            self.add_error("password2", forms.ValidationError(
                "Пароль совпадает с именем пользователя. Придумайте другой пароль.",
                code="password_matches_username",
            ))
        return data


class CatalogFilterForm(forms.Form):
    SORT_CHOICES = [
        ("new", "Сначала новые"),
        ("title", "По названию"),
        ("price", "Сначала дешёвые"),
        ("popular", "По популярности"),
    ]
    PRICE_CHOICES = [("", "Любая цена"), ("free", "Бесплатные"), ("paid", "Платные")]

    q = forms.CharField(label="Поиск", required=False, max_length=100)
    category = forms.ModelChoiceField(
        Category.objects.all(), to_field_name="slug", required=False,
        empty_label="Все категории", label="Категория",
    )
    level = forms.ChoiceField(choices=[("", "Любой уровень")] + Course.LEVELS, required=False, label="Уровень")
    price = forms.ChoiceField(choices=PRICE_CHOICES, required=False, label="Цена")
    teacher = forms.ModelChoiceField(
        User.objects.none(), required=False, empty_label="Все преподаватели", label="Преподаватель",
    )
    sort = forms.ChoiceField(choices=SORT_CHOICES, required=False, label="Сортировка")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        teachers = User.objects.filter(courses__is_published=True).distinct()
        self.fields["teacher"].queryset = teachers
        self.fields["teacher"].label_from_instance = lambda u: u.get_full_name() or u.username


class SiteLoginForm(LoginLimitMixin, AuthenticationForm):
    pass


class SiteAdminLoginForm(LoginLimitMixin, AdminAuthenticationForm):
    pass
