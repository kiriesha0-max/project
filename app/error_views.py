from django.shortcuts import render


def permission_denied(request, exception):
    return render(None, "403.html", status=403)


def page_not_found(request, exception):
    return render(None, "404.html", status=404)


def server_error(request):
    # A database failure must not trigger queries while rendering the response.
    return render(None, "500.html", status=500)


def csrf_failure(request, reason=""):
    return render(None, "403.html", {"stale_form": True}, status=403)
