"""Sign-in (web password + kiosk PIN), sleep mode and admin-only team management."""
import re
import time

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import Permission, User
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .access import ALL_FEATURES, FEATURE_GROUPS, ROLE_PRESETS, first_screen, get_member, require
from .models import TeamMember

PIN_RE = re.compile(r"^\d{4}$")
MAX_TRIES, LOCK_SECONDS = 5, 60
AVATAR_COLORS = ["#2f8cff", "#3fcf6e", "#ff8a3d", "#9b7bff", "#ff6fb1", "#38c6f4", "#ffb547", "#ff5d6c"]


def _safe_next(request, fallback):
    nxt = request.POST.get("next") or request.GET.get("next")
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        return nxt
    return fallback


# ---------------------------------------------------------------- sign in
def web_login(request):
    error = ""
    if request.method == "POST":
        user = authenticate(request, username=request.POST.get("username", "").strip(),
                            password=request.POST.get("password", ""))
        member = get_member(user) if user else None
        if member:
            login(request, user)
            request.session["kiosk_mode"] = False
            return redirect(_safe_next(request, first_screen(member)))
        error = "Wrong username or password."
    return render(request, "erp/login.html", {"error": error, "next": request.GET.get("next", ""),
                                              "kiosk": True, "no_idle": True})


def kiosk_login(request):
    error = ""
    locked_for = int(request.session.get("pin_lock_until", 0) - time.time())
    if request.method == "POST" and locked_for <= 0:
        member = TeamMember.objects.filter(pk=request.POST.get("member"), user__is_active=True).first()
        if member and member.check_pin(request.POST.get("pin", "")):
            login(request, member.user)
            request.session["kiosk_mode"] = True
            return redirect(_safe_next(request, "kiosk"))
        tries = request.session.get("pin_tries", 0) + 1
        request.session["pin_tries"] = tries
        if tries >= MAX_TRIES:
            request.session["pin_lock_until"] = time.time() + LOCK_SECONDS
            request.session["pin_tries"] = 0
            locked_for = LOCK_SECONDS
        error = "Wrong PIN – try again" if locked_for <= 0 else ""
    members = TeamMember.objects.filter(user__is_active=True).exclude(pin_hash="")
    return render(request, "erp/kiosk/login.html", {
        "members": members, "error": error, "locked_for": max(0, locked_for), "kiosk": True, "no_idle": True,
        "next": request.GET.get("next", ""), "selected": request.POST.get("member", ""),
    })


def kiosk_sleep(request):
    """Screensaver. Signs the user out; tapping wakes to the PIN screen."""
    if request.user.is_authenticated:
        logout(request)
    return render(request, "erp/kiosk/sleep.html", {"kiosk": True, "no_idle": True})


def ping(request):
    """Heartbeat from an active kiosk (the idle middleware refreshes last_seen)."""
    return HttpResponse(status=204)


@require_POST
def sign_out(request):
    kiosk = request.session.get("kiosk_mode", False)
    logout(request)
    return redirect("kiosk_login" if kiosk or request.POST.get("kiosk") else "login")


# ---------------------------------------------------------------- team ("Manage team" feature)
MASTER_MODELS = ["technique", "producttype", "machine", "customer"]


def _sync_master_data(user, allowed):
    """Master-data access = Django admin login + model permissions for the setup tables only."""
    perms = Permission.objects.filter(content_type__app_label="erp", content_type__model__in=MASTER_MODELS)
    if allowed:
        user.user_permissions.add(*perms)
    else:
        user.user_permissions.remove(*perms)


def _grantable(me):
    """Features this person may hand out: admins everything, others only what they have."""
    return set(ALL_FEATURES) if me.is_admin else set(me.features)


@never_cache
@require("team")
def team_list(request):
    members = TeamMember.objects.select_related("user").order_by("-is_admin", "full_name")
    return render(request, "erp/team/list.html", {"members": members, "groups": FEATURE_GROUPS,
                                                  "total_features": len(ALL_FEATURES)})


@never_cache
@require("team")
def team_edit(request, pk=None):
    member = get_object_or_404(TeamMember.objects.select_related("user"), pk=pk) if pk else None
    me = request.member
    if member and member.is_admin and not me.is_admin:
        messages.warning(request, "Only an admin can change another admin.")
        return redirect("team")
    grantable = _grantable(me)
    errors, data = {}, {}
    if request.method == "POST":
        p = request.POST
        data = {
            "full_name": p.get("full_name", "").strip(),
            "username": p.get("username", "").strip().lower(),
            "role_title": p.get("role_title", "").strip(),
            "phone": p.get("phone", "").strip(),
            "is_admin": p.get("is_admin") == "1" and me.is_admin,
            "features": [f for f in p.getlist("features") if f in grantable],
            "pin": p.get("pin", "").strip(),
            "password": p.get("password", ""),
        }
        if not data["full_name"]:
            errors["full_name"] = "Name is required."
        if not re.match(r"^[a-z0-9_.]{3,30}$", data["username"]):
            errors["username"] = "3–30 letters, numbers, dot or underscore."
        elif User.objects.filter(username=data["username"]).exclude(pk=member.user_id if member else None).exists():
            errors["username"] = "This username is taken."
        if data["pin"] and not PIN_RE.match(data["pin"]):
            errors["pin"] = "PIN must be exactly 4 digits."
        if not member and not data["pin"]:
            errors["pin"] = "Set a PIN so they can sign in at the kiosk."
        if data["password"] and len(data["password"]) < 6:
            errors["password"] = "Password must be at least 6 characters."
        if member and member.pk == request.member.pk and not data["is_admin"]:
            errors["is_admin"] = "You can't remove your own admin access."
        if not data["is_admin"] and not data["features"]:
            errors["features"] = "Tick at least one feature."

        if not errors:
            user = member.user if member else User(username=data["username"])
            user.username = data["username"]
            user.first_name = data["full_name"][:150]
            user.is_superuser = data["is_admin"]  # admins get full /admin
            user.is_staff = data["is_admin"] or "master_data" in data["features"]
            if data["password"]:
                user.set_password(data["password"])
            elif not member:
                user.set_unusable_password()
            new_password = data["password"]
            user.save()
            m = member or TeamMember(user=user, created_by=request.member,
                                     color=AVATAR_COLORS[TeamMember.objects.count() % len(AVATAR_COLORS)])
            m.full_name, m.role_title, m.phone = data["full_name"], data["role_title"], data["phone"]
            kept = [f for f in (member.features if member else []) if f not in grantable]  # can't remove what you can't grant
            m.is_admin, m.features = data["is_admin"], data["features"] + kept
            if data["pin"]:
                m.set_pin(data["pin"])
            if new_password:
                m.record_password(new_password)
            elif not member:
                m.password_sealed = ""
            m.save()
            _sync_master_data(user, "master_data" in data["features"] and not data["is_admin"])
            messages.success(request, f"{m.full_name} {'updated' if member else 'added to the team'}.")
            return redirect("team")
    elif member:
        data = {"full_name": member.full_name, "username": member.user.username, "role_title": member.role_title,
                "phone": member.phone, "is_admin": member.is_admin, "features": member.features}
    else:
        data = {"features": [], "is_admin": False}
    return render(request, "erp/team/form.html", {
        "member": member, "data": data, "errors": errors, "groups": FEATURE_GROUPS, "grantable": grantable,
        "can_make_admin": me.is_admin,
        "presets": {k: {"admin": v.get("admin", False), "features": v["features"]} for k, v in ROLE_PRESETS.items()},
    })


@require("team")
@require_POST
def team_toggle(request, pk):
    m = get_object_or_404(TeamMember.objects.select_related("user"), pk=pk)
    if m.pk == request.member.pk:
        messages.warning(request, "You can't deactivate yourself.")
    elif m.is_admin and not request.member.is_admin:
        messages.warning(request, "Only an admin can deactivate another admin.")
    else:
        m.user.is_active = not m.user.is_active
        m.user.save(update_fields=["is_active"])
        messages.success(request, f"{m.full_name} is now {'active' if m.user.is_active else 'deactivated'}.")
    return redirect("team")
