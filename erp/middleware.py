"""Signs a kiosk session out after inactivity (the browser also shows a sleep screen)."""
import time

from django.conf import settings
from django.contrib.auth import logout
from django.shortcuts import redirect


# App-shell files the browser fetches on its own: they must not count as a touch.
PASSIVE_PATHS = ("/manifest.webmanifest", "/sw.js", "/offline/")


class IdleTimeoutMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and request.path not in PASSIVE_PATHS:
            kiosk = request.session.get("kiosk_mode", False)
            limit = settings.KIOSK_IDLE_SECONDS if kiosk else settings.WEB_IDLE_SECONDS
            now = time.time()
            last = request.session.get("last_seen", now)
            if now - last > limit + 5:  # small grace for the client-side countdown
                logout(request)
                return redirect("kiosk_sleep" if kiosk else "login")
            request.session["last_seen"] = now
        return self.get_response(request)


class UploadProblemMiddleware:
    """A photo upload that can't work (photo storage misconfigured on the server) shows a clear page instead of
    "Server Error (500)". ATOMIC_REQUESTS has already undone the half-finished save."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        from django.shortcuts import render

        from .storage import PhotoStorageNotSetUp
        if isinstance(exception, PhotoStorageNotSetUp):
            import logging
            logging.getLogger("erp").error("Photo upload refused: %s", exception)
            kiosk = request.path.startswith("/kiosk/")
            return render(request, "erp/upload_problem.html", {"problem": str(exception), "kiosk": kiosk}, status=503)
        return None
