"""Uploaded photos on Cloudinary (used when CLOUDINARY_URL is set – see settings.STORAGES).

Vercel's file system is temporary, so artwork, delivery slips, bill photos and bank QR codes go to
Cloudinary. The database keeps only the name, e.g. "mehran-prints/grn/slip_k3j9x2.jpg"; Django's
normal `.url` turns it into a Cloudinary https link, so templates need no changes.
"""
import os
import secrets
import urllib.request

import cloudinary
import cloudinary.exceptions
import cloudinary.uploader
import cloudinary.utils
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible
from django.utils.text import get_valid_filename

RAW = "raw/"  # prefix for non-image files (Cloudinary keeps them as "raw" resources)


class PhotoStorageNotSetUp(Exception):
    """Photo uploads can't work until CLOUDINARY_URL is fixed on the server."""


@deconstructible
class CloudinaryStorage(Storage):
    def __init__(self, folder=None):
        self.folder = (folder or getattr(settings, "CLOUDINARY_FOLDER", "mehran-prints")).strip("/")
        self.problem = getattr(settings, "CLOUDINARY_PROBLEM", "") or (
            "" if os.environ.get("CLOUDINARY_URL") else
            "CLOUDINARY_URL is not set on the server. Add it in Vercel → Settings → Environment Variables, then redeploy.")
        if not self.problem:
            cloudinary.config(secure=True)  # reads CLOUDINARY_URL from the environment

    # every upload gets a fresh random suffix, so names never collide and no lookup is needed
    def get_available_name(self, name, max_length=None):
        folder, base = os.path.split(name)
        stem, ext = os.path.splitext(get_valid_filename(base))
        name = f"{self.folder}/{folder}/{stem[:40]}_{secrets.token_hex(4)}{ext.lower()}".replace("//", "/")
        return name

    def get_alternative_name(self, file_root, file_ext):
        return f"{file_root}_{secrets.token_hex(4)}{file_ext}"

    def exists(self, name):
        return False

    @staticmethod
    def _split(name):
        raw = name.startswith(RAW)
        if raw:
            return name[len(RAW):], "", "raw"
        public_id, ext = os.path.splitext(name)
        return public_id, ext.lstrip("."), "image"

    def _save(self, name, content):
        if self.problem:
            raise PhotoStorageNotSetUp(self.problem)
        try:
            return self._upload(name, content)
        except cloudinary.exceptions.AuthorizationRequired as e:
            raise PhotoStorageNotSetUp(
                "Cloudinary refused the API key / secret in CLOUDINARY_URL (" + type(e).__name__ + "). Copy the "
                "'API environment variable' again from the Cloudinary dashboard into Vercel, then redeploy.") from e
        except cloudinary.exceptions.Error as e:
            raise PhotoStorageNotSetUp(f"Cloudinary refused the upload ({type(e).__name__}). Try again in a minute.") from e

    def _upload(self, name, content):
        content.seek(0)
        public_id, ext = os.path.splitext(name)
        is_image = (getattr(content, "content_type", "") or "").startswith("image/") or ext.lower() in (
            ".jpg", ".jpeg", ".png", ".webp", ".gif", ".heic", ".heif", ".pdf", ".bmp", ".tif", ".tiff")
        if is_image:
            res = cloudinary.uploader.upload(content, public_id=public_id, resource_type="image", overwrite=False)
            return f"{res['public_id']}.{res.get('format') or ext.lstrip('.') or 'jpg'}"
        res = cloudinary.uploader.upload(content, public_id=name, resource_type="raw", overwrite=False)
        return RAW + res["public_id"]

    def url(self, name):
        if not name or self.problem:
            return ""
        public_id, ext, kind = self._split(name)
        url, _ = cloudinary.utils.cloudinary_url(public_id, resource_type=kind, format=ext or None, secure=True)
        return url

    def delete(self, name):
        if name and not self.problem:
            public_id, _, kind = self._split(name)
            cloudinary.uploader.destroy(public_id, resource_type=kind, invalidate=True)

    def _open(self, name, mode="rb"):
        with urllib.request.urlopen(self.url(name), timeout=20) as r:  # noqa: S310 – our own Cloudinary URL
            return ContentFile(r.read(), name=name)

    def size(self, name):
        return 0
