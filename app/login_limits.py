from datetime import timedelta
from hashlib import sha256
from unicodedata import normalize

from django.core.exceptions import ValidationError
from django.db.models import F
from django.utils import timezone

from .models import LoginAttempt

ATTEMPTS = 5
WINDOW = timedelta(minutes=15)


class LoginLimitMixin:
    """Keep account-and-address counters in the database shared by the login forms."""

    def clean(self):
        username = self.cleaned_data.get("username")
        password = self.cleaned_data.get("password")
        if self.request is None or not username or not password:
            return super().clean()

        address = self.request.META.get("REMOTE_ADDR", "")
        account = normalize("NFKC", username).casefold()
        key = sha256(f"{address}\n{account}".encode()).hexdigest()
        now = timezone.now()
        LoginAttempt.objects.get_or_create(key=key, defaults={"window_started": now})
        attempts = LoginAttempt.objects.filter(key=key)
        attempts.filter(window_started__lte=now - WINDOW).update(window_started=now, count=0)
        if not attempts.filter(count__lt=ATTEMPTS).update(count=F("count") + 1):
            raise ValidationError(
                "Слишком много попыток входа. Подождите 15 минут и попробуйте снова.",
                code="login_rate_limit",
            )

        data = super().clean()
        attempts.delete()
        return data
