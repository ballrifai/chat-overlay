"""Shared TikTok input checks for settings and manual INI edits."""
import re


def clean_tiktok(text):
    text = text.strip()
    if not text:
        return ""
    link = re.fullmatch(
        r"(?:https?://)?(?:(?:www|m)\.)?tiktok\.com/@([^/?#]+)(?:/live)?/?(?:[?#]\S*)?",
        text, re.IGNORECASE | re.ASCII)
    user = link.group(1) if link else text.removeprefix("@")
    if not re.fullmatch(r"[A-Za-z0-9._]{1,24}", user) or user.endswith("."):
        raise ValueError("Masukkan username atau tautan profil/live TikTok yang valid.")
    return user
