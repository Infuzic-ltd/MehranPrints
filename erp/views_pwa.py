"""Lets Chrome / Edge / Android install the ERP as a full-screen app."""
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.templatetags.static import static
from django.views.decorators.cache import cache_control

THEME = "#0b1220"


@cache_control(max_age=3600)
def manifest(request):
    return JsonResponse({
        "id": "/kiosk/",
        "name": "Mehran Prints ERP",
        "short_name": "Mehran Prints",
        "description": "Job tracking and staff kiosk for Mehran Prints",
        "start_url": "/kiosk/",
        "scope": "/",
        "display": "fullscreen",
        "display_override": ["fullscreen", "standalone"],
        "orientation": "any",
        "background_color": THEME,
        "theme_color": THEME,
        "icons": [
            {"src": static("erp/img/app-192.png"), "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": static("erp/img/app-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": static("erp/img/app-maskable-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
        "shortcuts": [
            {"name": "Staff kiosk", "url": "/kiosk/", "icons": [{"src": static("erp/img/app-192.png"), "sizes": "192x192"}]},
            {"name": "Manager dashboard", "url": "/dashboard/", "icons": [{"src": static("erp/img/app-192.png"), "sizes": "192x192"}]},
        ],
    }, content_type="application/manifest+json")


SW = """// Mehran Prints service worker: pages always come live from the factory server
// (nothing private is cached). Only the offline screen is stored, for when the network drops.
const CACHE = 'mp-shell-v1';
const SHELL = ['/offline/', '%(logo)s', '%(css)s'];
self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  if (req.mode === 'navigate') {
    e.respondWith(fetch(req).catch(() => caches.match('/offline/')));
  } else if (SHELL.some((p) => req.url.endsWith(p))) {
    e.respondWith(fetch(req).catch(() => caches.match(req)));
  }
});
"""


def service_worker(request):
    js = SW % {"logo": static("erp/img/logo-mark.png"), "css": static("erp/css/app.css")}
    resp = HttpResponse(js, content_type="application/javascript")
    resp["Service-Worker-Allowed"] = "/"
    resp["Cache-Control"] = "no-cache"
    return resp


def offline(request):
    return render(request, "erp/offline.html")
