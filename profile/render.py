#!/usr/bin/env python3
"""
Animated GitHub Profile README SVG card generator for Sayantan Bera (@sayantan-025).

Generates all cards into profile/cards/ using ONLY:
  - Standard library + fontTools + Pillow
  - Local fonts in profile/fonts/ (Bricolage Grotesque 500/700/800, Fragment Mono 400)
  - Brand logo path data in profile/icons.json (sourced from simple-icons)

Sandbox guarantees:
  - Zero JavaScript inside SVGs
  - Only inline <style> CSS keyframes and SMIL animations
  - Every font subset per-card with fontTools to exact used characters, embedded as base64 WOFF
  - Exact text width measurements from font hmtx tables
  - Strict XML escaping for every interpolated string (&, <, >, ")
  - Animations disabled under prefers-reduced-motion
  - STATIC=1 environment variable renders every card in its final resting frame
"""

from __future__ import annotations

import base64
import colorsys
import datetime as dt
import io
import json
import math
import os
import random
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from fontTools import subset
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw

# ---------------------------------------------------------------------------
# Paths & runtime flags
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent
CARDS_DIR = ROOT / "cards"
FONTS_DIR = ROOT / "fonts"
ICONS_PATH = ROOT / "icons.json"
CARDS_DIR.mkdir(parents=True, exist_ok=True)

STATIC = os.environ.get("STATIC", "0") == "1"
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()

# ---------------------------------------------------------------------------
# Theme palette (charcoal + warm accents, NEVER purple or cyan neon)
# ---------------------------------------------------------------------------
BG = "#0F1012"
BG_ELEV = "#15171B"
BG_WELL = "#1C1E22"
BORDER = "#26292E"
TEXT = "#F3EEE6"
MUTED = "#A29C94"

TANGERINE = "#FF8A3D"
BUTTER = "#FFD45C"
SAGE = "#8FD694"
BLUSH = "#FF9EB1"

HEAT = ["#1C1E22", "#2E4429", "#4C7A38", "#8FD694", "#FFD45C", "#FF8A3D"]

# Warm, harmonious language colors (no purple / cyan neon)
LANG_COLORS: dict[str, str] = {
    "TypeScript": TANGERINE,
    "JavaScript": BUTTER,
    "Python": SAGE,
    "CSS": BLUSH,
    "MDX": "#C8B8A6",
    "HTML": "#E86F4A",
    "Shell": "#94B88F",
    "C++": "#D9915B",
    "Java": "#E2B55E",
    "PHP": "#B8A58C",
    "SQL": "#A9C68D",
    "Go": "#D4A373",
    "Rust": "#C96A3B",
}
FALLBACK_LANG_PALETTE = [TANGERINE, BUTTER, SAGE, BLUSH, "#D9A875", "#B5A592"]

# ---------------------------------------------------------------------------
# Profile configuration (sourced from sayantanbera.com & github.com/sayantan-025)
# ---------------------------------------------------------------------------
PROFILE: dict[str, Any] = {
    "name": "Sayantan Bera",
    "username": "sayantan-025",
    "roles": [
        "Full-Stack Developer",
        "UI & Motion Engineer",
        "Creator of ZenBlocks",
        "AI Web App Builder",
    ],
    "location": "Kolkata, India",
    "college": "Panskura Banamali College · B.Sc CS '18–'21",
    "learning": "System Design, AI Agents & WebGL",
    "status": "open to work",
    "email": "sayantanbera25@gmail.com",
    "portfolio_url": "https://www.sayantanbera.com/",
    "linkedin_url": "https://www.linkedin.com/in/sayantanberadev/",
    "leetcode_user": "sayantan_025",
    "leetcode_url": "https://leetcode.com/u/sayantan_025/",
    "chat": [
        ("q", "Hey! Who are you?"),
        ("a", "I'm Sayantan — a full-stack dev from Kolkata crafting fast, tactile web apps."),
        ("q", "What's your proudest build?"),
        ("a", "ZenBlocks (15+ physics-animated UI blocks) & Career Lens AI for resume prep."),
        ("q", "Daily driver stack?"),
        ("a", "Next.js, TypeScript, Tailwind, GSAP, Node.js, Express, MongoDB & Supabase."),
        ("q", "What are you exploring next?"),
        ("a", "System design, AI agent workflows & WebGL shaders. Always open to collab!"),
    ],
    "projects": [
        {
            "name": "zenblocks",
            "repo": "sayantan-025/zenblocks",
            "url": "https://github.com/sayantan-025/zenblocks",
            "color": TANGERINE,
            "lang": "TypeScript",
            "stars_fallback": 12,
            "desc": "15+ reusable UI components with physics animations via shadcn/ui CLI.",
            "tech": [("nextjs", "Next.js"), ("gsap", "GSAP"), ("threejs", "Three.js")],
        },
        {
            "name": "carrer-lens-ai",
            "repo": "sayantan-025/carrer-lens-ai",
            "url": "https://github.com/sayantan-025/carrer-lens-ai",
            "color": BLUSH,
            "lang": "JavaScript",
            "stars_fallback": 0,
            "desc": "AI resume analyzer for skill gaps, ATS rewrites & interview prep.",
            "tech": [("react", "React"), ("nodejs", "Node.js"), ("mongodb", "MongoDB")],
        },
        {
            "name": "Rexa",
            "repo": "sayantan-025/Rexa",
            "url": "https://github.com/sayantan-025/Rexa",
            "color": SAGE,
            "lang": "TypeScript",
            "stars_fallback": 0,
            "desc": "AI career coach helping devs discover roles, sharpen skills & prepare.",
            "tech": [("nextjs", "Next.js"), ("clerk", "Clerk"), ("radixui", "Radix UI")],
        },
        {
            "name": "converso",
            "repo": "sayantan-025/converso",
            "url": "https://github.com/sayantan-025/converso",
            "color": BUTTER,
            "lang": "TypeScript",
            "stars_fallback": 0,
            "desc": "Real-time voice AI tutoring SaaS with live sessions, auth & analytics.",
            "tech": [("nextjs", "Next.js"), ("supabase", "Supabase"), ("sentry", "Sentry")],
        },
    ],
    "cp_defaults": [
        {
            "id": "leetcode",
            "name": "LeetCode",
            "color": TANGERINE,
            "handle": "@sayantan_025",
            "value": "136",
            "unit": "solved",
            "sub": "E 95 · M 40 · H 1",
            "progress": 0.45,
            "badge": "LIVE",
            "url": "https://leetcode.com/u/sayantan_025/",
        },
        {
            "id": "streak",
            "name": "Max Streak",
            "color": BLUSH,
            "handle": "LeetCode calendar",
            "value": "125",
            "unit": "days",
            "sub": "222 active days in 2026",
            "progress": 0.62,
            "badge": "LIVE",
            "url": "https://leetcode.com/u/sayantan_025/",
        },
        {
            "id": "beats",
            "name": "Easy Beats",
            "color": SAGE,
            "handle": "Percentile vs peers",
            "value": "89.0%",
            "unit": "beats",
            "sub": "Medium 69.7% · 554 AC",
            "progress": 0.89,
            "badge": "LIVE",
            "url": "https://leetcode.com/u/sayantan_025/",
        },
        {
            "id": "badges",
            "name": "2026 Badges",
            "color": BUTTER,
            "handle": "LeetCode milestones",
            "value": "3",
            "unit": "earned",
            "sub": "50 · 100 · 200 Days",
            "progress": 0.75,
            "badge": "LIVE",
            "url": "https://leetcode.com/u/sayantan_025/",
        },
    ],
    "buttons": [
        {"label": "Email", "icon": "gmail", "accent": BLUSH, "url": "mailto:sayantanbera25@gmail.com"},
        {"label": "LinkedIn", "icon": "linkedin", "accent": BUTTER, "url": "https://www.linkedin.com/in/sayantanberadev/"},
        {"label": "Portfolio", "icon": "vercel", "accent": TANGERINE, "url": "https://www.sayantanbera.com/"},
        {"label": "GitHub", "icon": "github", "accent": SAGE, "url": "https://github.com/sayantan-025"},
        {"label": "LeetCode", "icon": "leetcode", "accent": TANGERINE, "url": "https://leetcode.com/u/sayantan_025/"},
        {"label": "X", "icon": "x", "accent": BLUSH, "url": "https://x.com/sayanta54584306"},
        {"label": "ZenBlocks", "icon": "shadcnui", "accent": BUTTER, "url": "https://zenblocks-three.vercel.app/"},
    ],
}

# 36 Tech Stack items across 3 orbital rings (12 per ring)
TECH_RINGS: list[dict[str, Any]] = [
    {
        "title": "FRONTEND & MOTION",
        "core": "UI",
        "color": TANGERINE,
        "dur": 24,
        "dir": 1,
        "items": [
            "react", "nextjs", "typescript", "javascript",
            "html5", "css", "tailwindcss", "gsap",
            "framer", "threejs", "radixui", "vite",
        ],
    },
    {
        "title": "BACKEND & DATA",
        "core": "API",
        "color": SAGE,
        "dur": 28,
        "dir": -1,
        "items": [
            "nodejs", "express", "mongodb", "postgresql",
            "mysql", "redis", "sqlite", "supabase",
            "mongoose", "prisma", "graphql", "python",
        ],
    },
    {
        "title": "TOOLS & LANGUAGES",
        "core": "DEV",
        "color": BUTTER,
        "dur": 26,
        "dir": 1,
        "items": [
            "git", "github", "docker", "postman",
            "figma", "linux", "webpack", "clerk",
            "vercel", "cplusplus", "openjdk", "php",
        ],
    },
]

HEADER_ORBIT_ICONS = [
    "react", "nextjs", "typescript", "nodejs",
    "mongodb", "tailwindcss", "gsap", "threejs",
]

# ---------------------------------------------------------------------------
# Load icons
# ---------------------------------------------------------------------------
with open(ICONS_PATH, "r", encoding="utf-8") as _f:
    ICONS: dict[str, dict[str, str]] = json.load(_f)


# ---------------------------------------------------------------------------
# XML & color helpers
# ---------------------------------------------------------------------------
def esc(text: Any) -> str:
    s = str(text)
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_to_hex(r: int, g: int, b: int) -> str:
    return f"#{max(0,min(255,r)):02x}{max(0,min(255,g)):02x}{max(0,min(255,b)):02x}"


def rel_luminance(h: str) -> float:
    r, g, b = [c / 255.0 for c in hex_to_rgb(h)]
    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def darken_for_cream(h: str) -> str:
    """Darken very light brand colours so logos stay legible on glossy cream balls."""
    h = h.lstrip("#")
    if rel_luminance(h) <= 0.42:
        return f"#{h}"
    r, g, b = [c / 255.0 for c in hex_to_rgb(h)]
    hue, light, sat = colorsys.rgb_to_hls(r, g, b)
    # Keep hue, clamp lightness down into crisp mid-dark range
    light = min(light, 0.30)
    sat = min(sat * 1.15, 0.85) if sat > 0.1 else sat
    nr, ng, nb = colorsys.hls_to_rgb(hue, light, sat)
    return rgb_to_hex(int(nr * 255), int(ng * 255), int(nb * 255))


def icon_svg(slug: str, x: float, y: float, size: float, fill: str | None = None, opacity: float = 1.0) -> str:
    info = ICONS.get(slug)
    if not info:
        return ""
    color = fill if fill is not None else f"#{info['hex']}"
    scale = size / 24.0
    op_attr = f' opacity="{opacity:.3f}"' if opacity < 0.999 else ""
    return (
        f'<g transform="translate({x:.2f},{y:.2f}) scale({scale:.4f})"{op_attr}>'
        f'<path d="{esc(info["path"])}" fill="{esc(color)}"/>'
        f'</g>'
    )


def fmt_num(n: int) -> str:
    if n >= 10000:
        return f"{n/1000:.1f}k"
    return f"{n:,}"


# ---------------------------------------------------------------------------
# Font manager (hmtx width measurement + per-card fontTools WOFF subsetting)
# ---------------------------------------------------------------------------
class FontManager:
    def __init__(self) -> None:
        self.files = {
            ("Bricolage", 500): FONTS_DIR / "bricolage-500.woff",
            ("Bricolage", 700): FONTS_DIR / "bricolage-700.woff",
            ("Bricolage", 800): FONTS_DIR / "bricolage-800.woff",
            ("FragmentMono", 400): FONTS_DIR / "fragment-mono-400.woff",
        }
        self._metrics: dict[tuple[str, int], tuple[int, dict[int, str], dict[str, tuple[int, int]]]] = {}
        self._raw_cache: dict[tuple[str, int], bytes] = {}
        for key, path in self.files.items():
            raw = path.read_bytes()
            self._raw_cache[key] = raw
            tt = TTFont(io.BytesIO(raw))
            upm = tt["head"].unitsPerEm
            cmap = tt.getBestCmap() or {}
            hmtx = tt["hmtx"].metrics
            self._metrics[key] = (upm, cmap, hmtx)

    def width(self, text: str, family: str, weight: int, font_size: float, letter_spacing: float = 0.0) -> float:
        key = (family, weight)
        upm, cmap, hmtx = self._metrics[key]
        total = 0.0
        fallback_adv = hmtx.get("n", (int(upm * 0.55), 0))[0]
        for i, ch in enumerate(text):
            gname = cmap.get(ord(ch))
            adv = hmtx[gname][0] if gname and gname in hmtx else fallback_adv
            total += (adv / upm) * font_size
            if i < len(text) - 1:
                total += letter_spacing
        return total

    def wrap(self, text: str, family: str, weight: int, font_size: float, max_width: float, max_lines: int = 2) -> list[str]:
        words = text.split()
        lines: list[str] = []
        cur = ""
        for w in words:
            cand = w if not cur else f"{cur} {w}"
            if self.width(cand, family, weight, font_size) <= max_width or not cur:
                cur = cand
            else:
                lines.append(cur)
                cur = w
                if len(lines) == max_lines - 1:
                    break
        # append remainder if stopped early
        used = sum(len(l.split()) for l in lines)
        rem_words = words[used:]
        if rem_words:
            last = " ".join(rem_words)
            while self.width(last, family, weight, font_size) > max_width and len(last) > 4:
                last = last[:-2].rstrip() + "…"
            lines.append(last)
        elif cur and len(lines) < max_lines:
            lines.append(cur)
        return lines[:max_lines]

    def truncate(self, text: str, family: str, weight: int, font_size: float, max_width: float) -> str:
        if self.width(text, family, weight, font_size) <= max_width:
            return text
        out = text
        while len(out) > 1 and self.width(out + "…", family, weight, font_size) > max_width:
            out = out[:-1].rstrip()
        return out + "…"

    def subset_font_face(self, family: str, weight: int, chars: set[str]) -> str:
        key = (family, weight)
        tt = TTFont(io.BytesIO(self._raw_cache[key]))
        # Always include space to keep layout safe
        clean_chars = sorted(chars | {" "})
        opts = subset.Options()
        opts.flavor = "woff"
        opts.desubroutinize = False
        opts.hinting = False
        opts.name_IDs = [0, 1, 2, 4, 6]
        opts.layout_features = ["kern", "liga"]
        sub = subset.Subsetter(options=opts)
        sub.populate(text="".join(clean_chars))
        sub.subset(tt)
        buf = io.BytesIO()
        tt.save(buf)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        css_family = "Bricolage" if family == "Bricolage" else "FragmentMono"
        return (
            f"@font-face{{font-family:'{css_family}';font-style:normal;"
            f"font-weight:{weight};font-display:block;"
            f"src:url(data:font/woff;base64,{b64}) format('woff');}}"
        )


FM = FontManager()


def collect_text_chars(svg_body: str) -> set[str]:
    """Extract all visible characters inside <text> and <tspan> elements."""
    # Remove comments, style, script
    cleaned = re.sub(r"<style[^>]*>.*?</style>", "", svg_body, flags=re.S)
    texts = re.findall(r"<(?:text|tspan)[^>]*>([^<]+)</(?:text|tspan)>", cleaned)
    # Also handle nested tspans by stripping tags inside <text>...</text>
    for block in re.findall(r"<text[^>]*>(.*?)</text>", cleaned, flags=re.S):
        plain = re.sub(r"<[^>]+>", "", block)
        texts.append(plain)
    chars: set[str] = set()
    for t in texts:
        t = (
            t.replace("&amp;", "&")
            .replace("&lt;", "<")
            .replace("&gt;", ">")
            .replace("&quot;", '"')
        )
        chars.update(t)
    return chars


def font_faces_for(svg_body: str, needed: list[tuple[str, int]], extra_chars: str = "") -> str:
    chars = collect_text_chars(svg_body) | set(extra_chars)
    faces = [FM.subset_font_face(fam, wt, chars) for fam, wt in needed]
    return "\n".join(faces)


# ---------------------------------------------------------------------------
# Data fetching (GraphQL with GITHUB_TOKEN -> public REST/HTML -> sample fallback)
# ---------------------------------------------------------------------------
def http_get(url: str, data: bytes | None = None, headers: dict[str, str] | None = None, timeout: int = 12) -> tuple[int, bytes]:
    hdrs = {"User-Agent": "sayantan-profile-cards/1.0"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read()
    except Exception:
        return 0, b""


def compute_streaks(days: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute total, current streak, longest streak, and busiest day."""
    ordered = sorted(days, key=lambda d: d["date"])
    total = sum(d["count"] for d in ordered)
    if not ordered:
        return {
            "total": 0,
            "range_label": "—",
            "current": 0,
            "current_range": "—",
            "longest": 0,
            "longest_range": "—",
            "busiest": {"date": "2026-01-01", "count": 0},
        }

    def nice_date(iso: str) -> str:
        d = dt.date.fromisoformat(iso)
        return d.strftime("%b %d, %Y")

    def short_range(a: str, b: str) -> str:
        da, db = dt.date.fromisoformat(a), dt.date.fromisoformat(b)
        if da.year == db.year:
            return f"{da.strftime('%b %d')} – {db.strftime('%b %d, %Y')}"
        return f"{da.strftime('%b %d, %Y')} – {db.strftime('%b %d, %Y')}"

    # Longest streak
    best_len = 0
    best_start = best_end = ordered[0]["date"]
    cur_len = 0
    cur_start = ordered[0]["date"]
    for d in ordered:
        if d["count"] > 0:
            if cur_len == 0:
                cur_start = d["date"]
            cur_len += 1
            if cur_len > best_len:
                best_len = cur_len
                best_start = cur_start
                best_end = d["date"]
        else:
            cur_len = 0

    # Current streak (allow today to be 0 if user hasn't pushed yet today)
    end_idx = len(ordered) - 1
    if end_idx >= 0 and ordered[end_idx]["count"] == 0:
        end_idx -= 1
    c_len = 0
    c_end = ordered[end_idx]["date"] if end_idx >= 0 else ordered[-1]["date"]
    c_start = c_end
    i = end_idx
    while i >= 0 and ordered[i]["count"] > 0:
        c_start = ordered[i]["date"]
        c_len += 1
        i -= 1

    busiest = max(ordered, key=lambda d: (d["count"], d["date"]))
    return {
        "total": total,
        "range_label": short_range(ordered[0]["date"], ordered[-1]["date"]),
        "current": c_len,
        "current_range": short_range(c_start, c_end) if c_len > 0 else "Start today",
        "longest": best_len,
        "longest_range": short_range(best_start, best_end) if best_len > 0 else "—",
        "busiest": busiest,
    }


def sample_calendar() -> list[dict[str, Any]]:
    rng = random.Random(42)
    today = dt.date(2026, 12, 30)
    days = []
    for offset in range(364, -1, -1):
        d = today - dt.timedelta(days=offset)
        base = rng.random()
        if base < 0.34:
            cnt = 0
        elif base < 0.65:
            cnt = rng.randint(1, 2)
        elif base < 0.85:
            cnt = rng.randint(3, 5)
        elif base < 0.95:
            cnt = rng.randint(6, 9)
        else:
            cnt = rng.randint(10, 16)
        lvl = 0 if cnt == 0 else 1 if cnt <= 2 else 2 if cnt <= 5 else 3 if cnt <= 8 else 4 if cnt <= 12 else 5
        days.append({"date": d.isoformat(), "count": cnt, "level": lvl})
    return days


def fetch_github_graphql(username: str, token: str) -> dict[str, Any] | None:
    query = """
    query($login: String!) {
      user(login: $login) {
        login
        name
        followers { totalCount }
        createdAt
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false, orderBy: {field: STARGAZERS, direction: DESC}) {
          totalCount
          nodes {
            name
            stargazerCount
            description
            url
            primaryLanguage { name }
            languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
              edges { size node { name } }
            }
          }
        }
        repositoriesContributedTo(first: 1, contributionTypes: [COMMIT, PULL_REQUEST, ISSUE]) { totalCount }
        pullRequests { totalCount }
        issues { totalCount }
        contributionsCollection {
          totalCommitContributions
          restrictedContributionsCount
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
                contributionLevel
              }
            }
          }
        }
        avatarUrl(size: 460)
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
    st, body = http_get(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
        },
    )
    if st != 200:
        return None
    parsed = json.loads(body.decode("utf-8", errors="replace"))
    u = parsed.get("data", {}).get("user")
    if not u:
        return None

    lvl_map = {
        "NONE": 0,
        "FIRST_QUARTILE": 1,
        "SECOND_QUARTILE": 2,
        "THIRD_QUARTILE": 3,
        "FOURTH_QUARTILE": 4,
    }
    days: list[dict[str, Any]] = []
    for wk in u["contributionsCollection"]["contributionCalendar"]["weeks"]:
        for dd in wk["contributionDays"]:
            c = dd["contributionCount"]
            lv = lvl_map.get(dd["contributionLevel"], 0)
            if lv == 4 and c >= 10:
                lv = 5
            days.append({"date": dd["date"], "count": c, "level": lv})

    lang_bytes: dict[str, int] = {}
    stars = 0
    repo_stars: dict[str, int] = {}
    for node in u["repositories"]["nodes"]:
        stars += node["stargazerCount"]
        repo_stars[node["name"]] = node["stargazerCount"]
        for edge in node["languages"]["edges"]:
            lname = edge["node"]["name"]
            lang_bytes[lname] = lang_bytes.get(lname, 0) + edge["size"]

    created = dt.datetime.fromisoformat(u["createdAt"].replace("Z", "+00:00"))
    years = max(0.1, (dt.datetime.now(dt.timezone.utc) - created).days / 365.25)

    cc = u["contributionsCollection"]
    return {
        "source": "LIVE GRAPHQL",
        "is_sample": False,
        "followers": u["followers"]["totalCount"],
        "stars": stars,
        "repos": u["repositories"]["totalCount"],
        "contributed_to": u["repositoriesContributedTo"]["totalCount"],
        "commits": cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
        "prs": u["pullRequests"]["totalCount"],
        "issues": u["issues"]["totalCount"],
        "years": round(years, 1),
        "yearly_contributions": cc["contributionCalendar"]["totalContributions"],
        "days": days,
        "lang_bytes": lang_bytes,
        "repo_stars": repo_stars,
        "avatar_url": u.get("avatarUrl", f"https://avatars.githubusercontent.com/{username}"),
    }


def fetch_github_contributions_html(username: str) -> list[dict[str, Any]]:
    days: list[dict[str, Any]] = []
    st_c, b_c = http_get(f"https://github.com/users/{username}/contributions")
    if st_c == 200:
        html_s = b_c.decode("utf-8", errors="replace")
        cell_meta: dict[str, tuple[str, int]] = {}
        for m in re.finditer(r'<td[^>]*class="ContributionCalendar-day"[^>]*>', html_s):
            tag = m.group(0)
            mid = re.search(r'id="([^"]+)"', tag)
            md = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', tag)
            ml = re.search(r'data-level="(\d)"', tag)
            if mid and md and ml:
                cell_meta[mid.group(1)] = (md.group(1), int(ml.group(1)))
        counts_by_id: dict[str, int] = {}
        for m in re.finditer(r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]+)</tool-tip>', html_s):
            fid, txt = m.group(1), m.group(2).strip()
            mc = re.match(r"(\d+)\s+contribution", txt)
            counts_by_id[fid] = int(mc.group(1)) if mc else 0
        for cid, (date_s, lvl) in cell_meta.items():
            cnt = counts_by_id.get(cid, 0)
            if lvl == 4 and cnt >= 10:
                lvl = 5
            days.append({"date": date_s, "count": cnt, "level": lvl})
    return days


def fetch_github_public(username: str) -> dict[str, Any] | None:
    """Best-effort live public fetch when GITHUB_TOKEN is not set."""
    days = fetch_github_contributions_html(username)
    st_u, b_u = http_get(f"https://api.github.com/users/{username}")
    if st_u != 200:
        # REST API rate-limited; still use live contributions HTML + baseline metadata if available
        if not days:
            return None
        yearly = sum(d["count"] for d in days)
        return {
            "source": "LIVE CALENDAR + SAMPLE",
            "is_sample": True,
            "followers": 4,
            "stars": 13,
            "repos": 16,
            "contributed_to": 16,
            "commits": 952,
            "prs": 4,
            "issues": 0,
            "years": 3.5,
            "yearly_contributions": yearly,
            "days": days,
            "lang_bytes": {"TypeScript": 870342, "JavaScript": 490332, "MDX": 265230, "Python": 118410, "CSS": 35189, "HTML": 4299},
            "repo_stars": {"zenblocks": 12, "portfolio": 1},
            "avatar_url": f"https://avatars.githubusercontent.com/{username}",
        }
    u = json.loads(b_u.decode("utf-8", errors="replace"))

    st_r, b_r = http_get(f"https://api.github.com/users/{username}/repos?per_page=100&sort=updated")
    repos = json.loads(b_r.decode("utf-8", errors="replace")) if st_r == 200 else []
    stars = sum(r.get("stargazers_count", 0) for r in repos)
    repo_stars = {r["name"]: r.get("stargazers_count", 0) for r in repos}

    # Languages by bytes across top non-fork repos
    lang_bytes: dict[str, int] = {}
    for r in repos:
        if r.get("fork"):
            continue
        st_l, b_l = http_get(r["languages_url"], timeout=8)
        if st_l == 200:
            for k, v in json.loads(b_l.decode("utf-8", errors="replace")).items():
                lang_bytes[k] = lang_bytes.get(k, 0) + v

    # Search totals for PRs / issues / commits
    def search_total(q: str) -> int:
        st_s, b_s = http_get(f"https://api.github.com/search/{q}")
        if st_s == 200:
            return int(json.loads(b_s.decode("utf-8", errors="replace")).get("total_count", 0))
        return 0

    prs = search_total(f"issues?q=author:{username}+type:pr")
    issues = search_total(f"issues?q=author:{username}+type:issue")
    commits = search_total(f"commits?q=author:{username}")

    created = dt.datetime.fromisoformat(u["created_at"].replace("Z", "+00:00"))
    years = max(0.1, (dt.datetime.now(dt.timezone.utc) - created).days / 365.25)

    if not days:
        days = sample_calendar()

    yearly = sum(d["count"] for d in days)
    return {
        "source": "LIVE GITHUB",
        "is_sample": False,
        "followers": int(u.get("followers", 0)),
        "stars": stars,
        "repos": int(u.get("public_repos", len(repos))),
        "contributed_to": int(u.get("public_repos", len(repos))),
        "commits": commits or yearly,
        "prs": prs,
        "issues": issues,
        "years": round(years, 1),
        "yearly_contributions": yearly,
        "days": days,
        "lang_bytes": lang_bytes or {"TypeScript": 870000, "JavaScript": 490000, "MDX": 265000, "Python": 118000, "CSS": 35000, "HTML": 4300},
        "repo_stars": repo_stars,
        "avatar_url": u.get("avatar_url", f"https://avatars.githubusercontent.com/{username}"),
    }


def fetch_achievements(username: str) -> list[dict[str, str]]:
    st, body = http_get(f"https://github.com/{username}?tab=achievements")
    if st != 200:
        return [
            {"name": "Pull Shark", "tier": "x2", "earned": "1"},
            {"name": "YOLO", "tier": "", "earned": "1"},
        ]
    html_s = body.decode("utf-8", errors="replace")
    found: dict[str, dict[str, str]] = {}
    # Parse each achievement card block
    for m in re.finditer(r'alt="Achievement:\s*([^"]+)"', html_s):
        name = m.group(1).strip()
        if name in found:
            continue
        snippet = html_s[m.end() : m.end() + 450]
        mt = re.search(r'tier-label[^>]*>\s*([^<\s]+)\s*<', snippet)
        tier = mt.group(1).strip() if mt else ""
        found[name] = {"name": name, "tier": tier, "earned": "1"}
    if not found:
        return [
            {"name": "Pull Shark", "tier": "x2", "earned": "1"},
            {"name": "YOLO", "tier": "", "earned": "1"},
        ]
    return list(found.values())


def fetch_leetcode_live(username: str) -> dict[str, Any] | None:
    payload = json.dumps({
        "query": """query($username: String!) {
          matchedUser(username: $username) {
            badges { displayName }
            userCalendar { streak totalActiveDays }
            submitStats { acSubmissionNum { difficulty count submissions } }
            problemsSolvedBeatsStats { difficulty percentage }
          }
        }""",
        "variables": {"username": username},
    }).encode("utf-8")
    st, body = http_get(
        "https://leetcode.com/graphql",
        data=payload,
        headers={"Content-Type": "application/json", "Referer": "https://leetcode.com"},
    )
    if st != 200:
        return None
    d = json.loads(body.decode("utf-8", errors="replace"))
    mu = d.get("data", {}).get("matchedUser")
    if not mu:
        return None
    sub_list = mu.get("submitStats", {}).get("acSubmissionNum", [])
    counts = {item["difficulty"]: item["count"] for item in sub_list}
    subs_all = next((item.get("submissions", 0) for item in sub_list if item["difficulty"] == "All"), 0)
    beats = {item["difficulty"]: item.get("percentage") for item in mu.get("problemsSolvedBeatsStats", [])}
    cal = mu.get("userCalendar") or {}
    badges = [b.get("displayName", "") for b in (mu.get("badges") or []) if b.get("displayName")]
    return {
        "total": counts.get("All", 0),
        "easy": counts.get("Easy", 0),
        "medium": counts.get("Medium", 0),
        "hard": counts.get("Hard", 0),
        "subs_all": subs_all,
        "streak": int(cal.get("streak", 0)),
        "active_days": int(cal.get("totalActiveDays", 0)),
        "easy_beats": beats.get("Easy"),
        "med_beats": beats.get("Medium"),
        "badges": badges,
    }


def load_avatar(url: str) -> tuple[str, list[tuple[int, int, int, int, int, str]]]:
    """
    Returns (base64 JPEG data URI, list of ~450 circular colour tiles).
    Tile tuple: (row, col, cx, cy, size, hex_color).
    """
    st, raw = http_get(url)
    if st == 200 and raw:
        img = Image.open(io.BytesIO(raw)).convert("RGB")
    else:
        # Clean stylized fallback avatar in warm charcoal/tangerine tones
        img = Image.new("RGB", (240, 240), (24, 26, 30))
        dr = ImageDraw.Draw(img)
        dr.ellipse((24, 24, 216, 216), fill=(255, 138, 61))
        dr.ellipse((78, 56, 162, 140), fill=(243, 238, 230))
        dr.pieslice((38, 138, 202, 268), 180, 360, fill=(15, 16, 18))

    # Square center crop
    w, h = img.size
    side = min(w, h)
    img = img.crop(((w - side) // 2, (h - side) // 2, (w + side) // 2, (h + side) // 2))

    # Embedded circular photo JPEG (220x220 crisp & lightweight)
    photo = img.resize((220, 220), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    photo.save(buf, format="JPEG", quality=84, optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    data_uri = f"data:image/jpeg;base64,{b64}"

    # Sample 24x24 grid -> keep cells inside circular disk => ~452 tiles!
    grid_n = 24
    small = img.resize((grid_n, grid_n), Image.Resampling.BOX)
    px = small.load()
    tiles: list[tuple[int, int, int, int, int, str]] = []
    radius_px = 94.0
    tile_sz = (radius_px * 2) / grid_n
    center = (grid_n - 1) / 2.0
    for r in range(grid_n):
        for c in range(grid_n):
            dist = math.hypot(c - center, r - center)
            if dist <= center + 0.48:
                rv, gv, bv = px[c, r]
                tiles.append((r, c, c, r, grid_n, rgb_to_hex(rv, gv, bv)))
    return data_uri, tiles


def gather_data() -> dict[str, Any]:
    username = PROFILE["username"]
    data = None
    if GITHUB_TOKEN:
        data = fetch_github_graphql(username, GITHUB_TOKEN)
    if data is None:
        data = fetch_github_public(username)
    if data is None:
        data = {
            "source": "SAMPLE DATA",
            "is_sample": True,
            "followers": 4,
            "stars": 13,
            "repos": 16,
            "contributed_to": 16,
            "commits": 952,
            "prs": 4,
            "issues": 0,
            "years": 3.5,
            "yearly_contributions": 639,
            "days": sample_calendar(),
            "lang_bytes": {"TypeScript": 870342, "JavaScript": 490332, "MDX": 265230, "Python": 118410, "CSS": 35189, "HTML": 4299},
            "repo_stars": {"zenblocks": 12, "portfolio": 1},
            "avatar_url": f"https://avatars.githubusercontent.com/{username}",
        }

    data["streaks"] = compute_streaks(data["days"])
    data["achievements"] = fetch_achievements(username)
    data["avatar_uri"], data["avatar_tiles"] = load_avatar(data["avatar_url"])

    # Problem solving cards (all live from LeetCode)
    cp_list = [dict(x) for x in PROFILE["cp_defaults"]]
    lc = fetch_leetcode_live(PROFILE["leetcode_user"])
    if lc and lc["total"] > 0:
        cp_list[0]["value"] = str(lc["total"])
        cp_list[0]["sub"] = f"E {lc['easy']} · M {lc['medium']} · H {lc['hard']}"
        cp_list[0]["progress"] = min(0.98, lc["total"] / 300.0)
        cp_list[0]["badge"] = "LIVE"

        cp_list[1]["value"] = str(lc["streak"])
        cp_list[1]["sub"] = f"{lc['active_days']} active days in 2026"
        cp_list[1]["progress"] = min(0.98, lc["streak"] / 200.0)
        cp_list[1]["badge"] = "LIVE"

        eb = lc["easy_beats"]
        mb = lc["med_beats"]
        if eb is not None:
            cp_list[2]["value"] = f"{eb:.1f}%"
            cp_list[2]["progress"] = min(0.98, eb / 100.0)
        mb_str = f"Medium {mb:.1f}%" if mb is not None else "Medium —"
        cp_list[2]["sub"] = f"{mb_str} · {lc['subs_all']} AC"
        cp_list[2]["badge"] = "LIVE"

        nb = len(lc["badges"])
        cp_list[3]["value"] = str(nb)
        cp_list[3]["sub"] = (
            "50 · 100 · 200 Days"
            if nb == 3 and any("200" in b for b in lc["badges"])
            else " · ".join(b.replace(" Badge 2026", "") for b in lc["badges"][:3]) or "Earned milestones"
        )
        cp_list[3]["progress"] = min(0.98, nb / 4.0)
        cp_list[3]["badge"] = "LIVE"
    else:
        for item in cp_list:
            item["badge"] = "CACHED"
    data["cp"] = cp_list
    return data


# ---------------------------------------------------------------------------
# Card wrapper helper
# ---------------------------------------------------------------------------
def build_svg(
    width: int,
    height: int,
    defs: str,
    style: str,
    body: str,
    font_specs: list[tuple[str, int]],
    extra_chars: str = "",
    radius: int = 18,
    draw_frame: bool = True,
) -> str:
    faces = font_faces_for(body, font_specs, extra_chars=extra_chars)
    reduce_css = ""
    if not STATIC:
        reduce_css = (
            "@media (prefers-reduced-motion: reduce){"
            "*,*::before,*::after{animation:none !important;transition:none !important;}"
            ".rm-show{opacity:1 !important;transform:none !important;clip-path:none !important;}"
            ".rm-hide{opacity:0 !important;}"
            "}"
        )
    frame = ""
    if draw_frame:
        frame = (
            f'<rect x="0.75" y="0.75" width="{width-1.5:.2f}" height="{height-1.5:.2f}" '
            f'rx="{radius}" fill="{BG}" stroke="{BORDER}" stroke-width="1.5"/>'
        )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'role="img">'
        f'<defs>{defs}</defs>'
        f'<style>{faces}\n'
        f'text{{text-rendering:geometricPrecision;}}'
        f'{"" if STATIC else style}'
        f'{reduce_css}'
        f'</style>'
        f'{frame}'
        f'{body}'
        f'</svg>'
    )
    # Strict XML validation before returning!
    try:
        ET.fromstring(svg)
    except ET.ParseError as e:
        raise RuntimeError(f"Generated invalid SVG XML: {e}") from e
    return svg


# ---------------------------------------------------------------------------
# Card 01: Header (1280 x 440)
# ---------------------------------------------------------------------------
def render_header(data: dict[str, Any]) -> str:
    W, H = 1280, 440
    cx, cy = 246, 220
    r_photo = 92
    r_ring = 104
    r_halo_in = 117
    r_orbit = 166

    # Weekly contributions (52 bars around avatar)
    days = sorted(data["days"], key=lambda d: d["date"])
    weeks_totals = []
    # group into 52 buckets of 7
    tail = days[-364:] if len(days) >= 364 else days
    for i in range(52):
        chunk = tail[i * 7 : (i + 1) * 7] if len(tail) >= 364 else []
        s = sum(d["count"] for d in chunk)
        weeks_totals.append(s)
    max_wk = max(weeks_totals) if max(weeks_totals) > 0 else 1

    halo_bars = []
    for i, val in enumerate(weeks_totals):
        ang = (i / 52.0) * 360.0 - 90.0
        rad = math.radians(ang)
        norm = val / max_wk
        blen = 6.0 + norm * 32.0
        if val == 0:
            col = HEAT[0]
        elif norm < 0.2:
            col = HEAT[1]
        elif norm < 0.42:
            col = HEAT[2]
        elif norm < 0.65:
            col = HEAT[3]
        elif norm < 0.85:
            col = HEAT[4]
        else:
            col = HEAT[5]
        x1 = cx + math.cos(rad) * r_halo_in
        y1 = cy + math.sin(rad) * r_halo_in
        x2 = cx + math.cos(rad) * (r_halo_in + blen)
        y2 = cy + math.sin(rad) * (r_halo_in + blen)
        halo_bars.append(
            f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
            f'stroke="{col}" stroke-width="3.6" stroke-linecap="round"/>'
        )

    # 8 orbiting tech logos on dashed circle
    orbit_nodes = []
    for i, slug in enumerate(HEADER_ORBIT_ICONS):
        ang = (i / len(HEADER_ORBIT_ICONS)) * 2 * math.pi - math.pi / 2
        ox = cx + math.cos(ang) * r_orbit
        oy = cy + math.sin(ang) * r_orbit
        col = darken_for_cream(ICONS[slug]["hex"])
        counter_rot = ""
        if not STATIC:
            counter_rot = (
                f'<animateTransform attributeName="transform" type="rotate" '
                f'from="0 {ox:.1f} {oy:.1f}" to="-360 {ox:.1f} {oy:.1f}" '
                f'dur="30s" repeatCount="indefinite"/>'
            )
        orbit_nodes.append(
            f'<g>{counter_rot}'
            f'<circle cx="{ox:.2f}" cy="{oy:.2f}" r="15" fill="#F2ECE2" stroke="{BORDER}" stroke-width="1.4"/>'
            f'{icon_svg(slug, ox - 8.5, oy - 8.5, 17, fill=col)}'
            f'</g>'
        )

    orbit_spin = ""
    if not STATIC:
        orbit_spin = (
            f'<animateTransform attributeName="transform" type="rotate" '
            f'from="0 {cx} {cy}" to="360 {cx} {cy}" dur="30s" repeatCount="indefinite"/>'
        )

    # ~450 colour tiles sampled from the avatar photo
    rng = random.Random(25)
    tile_elems = []
    tiles = data["avatar_tiles"]
    for idx, (r, c, _, _, grid_n, col) in enumerate(tiles):
        tsz = (r_photo * 2) / grid_n
        tx = cx - r_photo + c * tsz
        ty = cy - r_photo + r * tsz
        # Deterministic scatter offset outside avatar
        ang = math.atan2(ty - cy, tx - cx) + rng.uniform(-0.55, 0.55)
        dist = rng.uniform(55, 145)
        dx = math.cos(ang) * dist
        dy = math.sin(ang) * dist
        rot = rng.uniform(-160, 160)
        delay = (r * 0.018 + rng.uniform(0, 0.25))
        style_attr = f'style="--dx:{dx:.1f}px;--dy:{dy:.1f}px;--r:{rot:.1f}deg;animation-delay:{delay:.2f}s"'
        tile_elems.append(
            f'<rect class="tile rm-hide" x="{tx:.2f}" y="{ty:.2f}" '
            f'width="{tsz+0.6:.2f}" height="{tsz+0.6:.2f}" rx="1.2" fill="{col}" {style_attr}/>'
        )

    # Typewriter roles (4 roles cycling on 12s loop, exact hmtx width!)
    roles = PROFILE["roles"]
    role_font_sz = 23.0
    role_y = 212
    rx_start = 486
    role_widths = [FM.width(r, "FragmentMono", 400, role_font_sz) for r in roles]
    role_css_parts = []
    role_nodes = []
    cycle = 12.0
    slot = cycle / len(roles)
    for i, (rtxt, rw) in enumerate(zip(roles, role_widths)):
        rw_pad = rw + 4
        # Percentages within 12s loop: appear, type, hold, erase
        t0 = (i * slot) / cycle * 100.0
        t1 = (i * slot + 0.08) / cycle * 100.0
        t2 = (i * slot + 0.85) / cycle * 100.0
        t3 = (i * slot + 2.35) / cycle * 100.0
        t4 = (i * slot + 2.75) / cycle * 100.0
        t5 = (i * slot + 2.95) / cycle * 100.0
        if i == 0 and STATIC:
            role_nodes.append(
                f'<text x="{rx_start}" y="{role_y}" font-family="FragmentMono" font-size="{role_font_sz}" fill="{TANGERINE}">{esc(rtxt)}</text>'
                f'<rect x="{rx_start + rw + 6:.1f}" y="{role_y - 19}" width="11" height="24" rx="2" fill="{TANGERINE}"/>'
            )
            break
        role_css_parts.append(
            f'@keyframes rw{i}{{0%,{max(0,t0-0.1):.2f}%{{width:0;opacity:0}}'
            f'{t0:.2f}%{{width:0;opacity:1}}'
            f'{t2:.2f}%{{width:{rw_pad:.1f}px;opacity:1}}'
            f'{t3:.2f}%{{width:{rw_pad:.1f}px;opacity:1}}'
            f'{t4:.2f}%{{width:0;opacity:1}}'
            f'{t5:.2f}%,100%{{width:0;opacity:0}}}}'
            f'@keyframes rc{i}{{0%,{max(0,t0-0.1):.2f}%{{transform:translateX(0);opacity:0}}'
            f'{t0:.2f}%{{transform:translateX(0);opacity:1}}'
            f'{t2:.2f}%{{transform:translateX({rw+6:.1f}px);opacity:1}}'
            f'{t3:.2f}%{{transform:translateX({rw+6:.1f}px);opacity:1}}'
            f'{t4:.2f}%{{transform:translateX(0);opacity:1}}'
            f'{t5:.2f}%,100%{{transform:translateX(0);opacity:0}}}}'
            f'.rcp{i}{{animation:rw{i} {cycle}s linear infinite;}}'
            f'.rcur{i}{{animation:rc{i} {cycle}s linear infinite;}}'
        )
        cls_txt = "rm-show" if i == 0 else "rm-hide"
        role_nodes.append(
            f'<clipPath id="roleClip{i}"><rect class="rcp{i}" x="{rx_start}" y="{role_y-24}" width="{rw_pad if i==0 else 0:.1f}" height="32"/></clipPath>'
            f'<g class="{cls_txt}" clip-path="url(#roleClip{i})">'
            f'<text x="{rx_start}" y="{role_y}" font-family="FragmentMono" font-size="{role_font_sz}" fill="{TANGERINE}">{esc(rtxt)}</text>'
            f'</g>'
            f'<rect class="rcur{i} {"rm-hide" if i>0 else ""}" x="{rx_start}" y="{role_y-19}" width="11" height="23" rx="2" fill="{TANGERINE}" opacity="0"/>'
        )
        if i == 0:
            # Show static cursor fallback when reduced motion
            pass

    # Info lines with hand-drawn icons
    pin_icon = (
        '<path d="M8 1.5C5.2 1.5 3 3.7 3 6.5c0 3.7 5 8 5 8s5-4.3 5-8c0-2.8-2.2-5-5-5zm0 6.8a1.8 1.8 0 1 1 0-3.6 1.8 1.8 0 0 1 0 3.6z" '
        f'fill="{BLUSH}"/>'
    )
    cap_icon = (
        f'<path d="M8 2L1 5.5 8 9l5.5-2.75V10.5h1.2V5.5L8 2zM3.5 8.1v2.6C3.5 11.9 5.5 13 8 13s4.5-1.1 4.5-2.3V8.1L8 10.4 3.5 8.1z" fill="{BUTTER}"/>'
    )
    spark_icon = (
        f'<path d="M8 1l1.7 4.3L14 7l-4.3 1.7L8 13l-1.7-4.3L2 7l4.3-1.7L8 1z" fill="{SAGE}"/>'
    )

    # Bottom 4 stats strip
    stat_items = [
        ("FOLLOWERS", fmt_num(data["followers"]), TANGERINE),
        ("STARS", fmt_num(data["stars"]), BUTTER),
        ("REPOS", fmt_num(data["repos"]), SAGE),
        ("CONTRIBS / YR", fmt_num(data["yearly_contributions"]), BLUSH),
    ]
    stat_cards = []
    sw = 171
    sgap = 16
    sy = 334
    for i, (lbl, val, acc) in enumerate(stat_items):
        sx = rx_start + i * (sw + sgap)
        stat_cards.append(
            f'<rect x="{sx}" y="{sy}" width="{sw}" height="68" rx="12" fill="{BG_ELEV}" stroke="{BORDER}" stroke-width="1.2"/>'
            f'<circle cx="{sx+18}" cy="{sy+21}" r="3.6" fill="{acc}"/>'
            f'<text x="{sx+28}" y="{sy+25}" font-family="FragmentMono" font-size="10.5" letter-spacing="0.8" fill="{MUTED}">{esc(lbl)}</text>'
            f'<text x="{sx+18}" y="{sy+54}" font-family="Bricolage" font-weight="800" font-size="26" fill="{TEXT}">{esc(val)}</text>'
        )

    # Source pill top-right
    src_text = data["source"]
    src_w = FM.width(src_text, "FragmentMono", 400, 10.5, 0.8) + 28
    src_x = W - 40 - src_w
    src_dot = SAGE if not data["is_sample"] else BUTTER

    # Status bubble next to avatar
    st_txt = PROFILE["status"]
    st_w = FM.width(st_txt, "FragmentMono", 400, 11) + 32
    st_bx = cx + 26
    st_by = cy + 68

    # Name fit check
    name_sz = 70
    name_max = W - rx_start - 48
    if FM.width(PROFILE["name"], "Bricolage", 800, name_sz) > name_max:
        name_sz = 58

    defs = f"""
    <radialGradient id="hGlow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{TANGERINE}" stop-opacity="0.16"/>
      <stop offset="55%" stop-color="{BUTTER}" stop-opacity="0.05"/>
      <stop offset="100%" stop-color="{BG}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="ringGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{TANGERINE}"/>
      <stop offset="50%" stop-color="{BUTTER}"/>
      <stop offset="100%" stop-color="{SAGE}"/>
    </linearGradient>
    <linearGradient id="scanGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="48%" stop-color="#FFD45C" stop-opacity="0.45"/>
      <stop offset="55%" stop-color="#FFFFFF" stop-opacity="0.65"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="avatarClip">
      <circle cx="{cx}" cy="{cy}" r="{r_photo}"/>
    </clipPath>
    <pattern id="subtleGrid" width="32" height="32" patternUnits="userSpaceOnUse">
      <path d="M 32 0 L 0 0 0 32" fill="none" stroke="#FFFFFF" stroke-opacity="0.025" stroke-width="1"/>
    </pattern>
    """

    style = f"""
    @keyframes ringSpin{{from{{transform:rotate(0deg)}}to{{transform:rotate(360deg)}}}}
    .ring-spin{{transform-box:fill-box;transform-origin:center;animation:ringSpin 9s linear infinite;}}
    @keyframes pulseDot{{0%,100%{{opacity:1;transform:scale(1)}}50%{{opacity:0.45;transform:scale(0.82)}}}}
    .pulse-dot{{transform-box:fill-box;transform-origin:center;animation:pulseDot 2.2s ease-in-out infinite;}}
    @keyframes tileFly{{
      0%{{transform:translate(var(--dx),var(--dy)) rotate(var(--r)) scale(0.35);opacity:0;}}
      10%{{opacity:1;}}
      22%{{transform:translate(0px,0px) rotate(0deg) scale(1);opacity:1;}}
      31%{{transform:translate(0px,0px) rotate(0deg) scale(1);opacity:0;}}
      78%{{transform:translate(0px,0px) rotate(0deg) scale(1);opacity:0;}}
      84%{{transform:translate(0px,0px) rotate(0deg) scale(1);opacity:1;}}
      96%,100%{{transform:translate(var(--dx),var(--dy)) rotate(var(--r)) scale(0.35);opacity:0;}}
    }}
    .tile{{transform-box:fill-box;transform-origin:center;animation:tileFly 14s cubic-bezier(.22,.8,.28,1) infinite;}}
    @keyframes photoShow{{
      0%,20%{{opacity:0;}}
      30%,78%{{opacity:1;}}
      86%,100%{{opacity:0;}}
    }}
    .photo-fade{{animation:photoShow 14s ease-in-out infinite;}}
    @keyframes scanSweep{{
      0%,32%{{transform:translateX(-220px);opacity:0;}}
      36%{{opacity:1;}}
      52%{{transform:translateX(220px);opacity:1;}}
      55%,100%{{transform:translateX(220px);opacity:0;}}
    }}
    .scan-beam{{animation:scanSweep 14s ease-in-out infinite;}}
    @keyframes blinkCur{{0%,49%{{opacity:1}}50%,100%{{opacity:0}}}}
    {''.join(role_css_parts)}
    """

    # Subtle background grid clipped inside rounded card
    body = f"""
    <rect x="2" y="2" width="{W-4}" height="{H-4}" rx="17" fill="url(#subtleGrid)"/>
    <circle cx="{cx}" cy="{cy}" r="210" fill="url(#hGlow)"/>

    <!-- Subtle warm decorative accent line top-left -->
    <rect x="486" y="42" width="44" height="3" rx="1.5" fill="{TANGERINE}"/>

    <!-- Source pill top-right -->
    <rect x="{src_x:.1f}" y="34" width="{src_w:.1f}" height="24" rx="12" fill="{BG_WELL}" stroke="{BORDER}" stroke-width="1"/>
    <circle class="pulse-dot" cx="{src_x+12:.1f}" cy="46" r="3.2" fill="{src_dot}"/>
    <text x="{src_x+20:.1f}" y="49.5" font-family="FragmentMono" font-size="10.5" letter-spacing="0.8" fill="{MUTED}">{esc(src_text)}</text>

    <!-- Orbiting dashed circle + 8 tech logos -->
    <circle cx="{cx}" cy="{cy}" r="{r_orbit}" fill="none" stroke="{BORDER}" stroke-width="1.3" stroke-dasharray="5 6"/>
    <g>{orbit_spin}{''.join(orbit_nodes)}</g>

    <!-- 52-bar weekly contribution radial halo -->
    <g>{''.join(halo_bars)}</g>

    <!-- Spinning tangerine-butter-sage gradient ring -->
    <circle class="ring-spin" cx="{cx}" cy="{cy}" r="{r_ring}" fill="none" stroke="url(#ringGrad)" stroke-width="4.5" stroke-dasharray="190 46 110 38" stroke-linecap="round"/>

    <!-- Avatar backing circle -->
    <circle cx="{cx}" cy="{cy}" r="{r_photo}" fill="{BG_WELL}" stroke="{BORDER}" stroke-width="1.5"/>

    <!-- Avatar: mosaic tiles + real photo cross-fade + light scan sweep -->
    <g clip-path="url(#avatarClip)">
      <image class="photo-fade rm-show" href="{data['avatar_uri']}" x="{cx-r_photo}" y="{cy-r_photo}" width="{r_photo*2}" height="{r_photo*2}" preserveAspectRatio="xMidYMid slice"/>
      {''.join(tile_elems) if not STATIC else ''}
      <g class="scan-beam rm-hide">
        <rect x="{cx-48}" y="{cy-r_photo-10}" width="64" height="{r_photo*2+20}" fill="url(#scanGrad)" transform="skewX(-18)"/>
      </g>
    </g>

    <!-- Status bubble -->
    <rect x="{st_bx}" y="{st_by}" width="{st_w:.1f}" height="28" rx="14" fill="{BG_ELEV}" stroke="{BORDER}" stroke-width="1.4"/>
    <circle class="pulse-dot" cx="{st_bx+13}" cy="{st_by+14}" r="3.8" fill="{SAGE}"/>
    <text x="{st_bx+23}" y="{st_by+18}" font-family="FragmentMono" font-size="11" fill="{TEXT}">{esc(st_txt)}</text>

    <!-- Right Hero Content -->
    <text x="{rx_start}" y="86" font-family="FragmentMono" font-size="15.5" fill="{MUTED}"><tspan fill="{SAGE}">~/github</tspan> <tspan fill="{TANGERINE}">$</tspan> whoami</text>

    <text x="{rx_start-2}" y="162" font-family="Bricolage" font-weight="800" font-size="{name_sz}" letter-spacing="-1.6" fill="{TEXT}">{esc(PROFILE['name'])}</text>

    <!-- Cycling monospace typewriter roles -->
    {''.join(role_nodes)}

    <!-- Location / College / Learning -->
    <g transform="translate({rx_start}, 235)">{pin_icon}</g>
    <text x="{rx_start+24}" y="248" font-family="Bricolage" font-weight="500" font-size="15.5" fill="{TEXT}">{esc(PROFILE['location'])}</text>

    <g transform="translate({rx_start}, 264)">{cap_icon}</g>
    <text x="{rx_start+24}" y="277" font-family="Bricolage" font-weight="500" font-size="15.5" fill="{MUTED}">{esc(PROFILE['college'])}</text>

    <g transform="translate({rx_start}, 293)">{spark_icon}</g>
    <text x="{rx_start+24}" y="306" font-family="Bricolage" font-weight="500" font-size="15.5" fill="{MUTED}">Learning <tspan fill="{SAGE}">{esc(PROFILE['learning'])}</tspan></text>

    <!-- Hairline divider -->
    <line x1="{rx_start}" y1="322" x2="{W-44}" y2="322" stroke="{BORDER}" stroke-width="1"/>

    <!-- Bottom 4 metric tiles -->
    {''.join(stat_cards)}
    """
    return build_svg(
        W, H, defs, style, body,
        font_specs=[("Bricolage", 500), ("Bricolage", 700), ("Bricolage", 800), ("FragmentMono", 400)],
        extra_chars="".join(roles) + PROFILE["name"],
    )


# ---------------------------------------------------------------------------
# Card 02: About Chat App (1280 x 588)
# ---------------------------------------------------------------------------
def render_about(data: dict[str, Any]) -> str:
    W, H = 1280, 588
    chat = PROFILE["chat"]
    cycle = 22.0
    pad_x = 40

    defs = f"""
    <clipPath id="miniAvClip"><circle cx="58" cy="40" r="20"/></clipPath>
    <clipPath id="chatInner"><rect x="1" y="1" width="{W-2}" height="{H-2}" rx="17"/></clipPath>
    """

    bubble_css = []
    bubble_els = []
    y = 98
    font_sz = 15.0
    line_h = 22.0
    max_bw = 700.0
    pad_bx, pad_by = 18.0, 12.0

    for i, (side, msg) in enumerate(chat):
        lines = FM.wrap(msg, "Bricolage", 500, font_sz, max_bw - 2 * pad_bx, max_lines=2)
        tw = max(FM.width(l, "Bricolage", 500, font_sz) for l in lines)
        bw = max(92.0, tw + 2 * pad_bx)
        bh = len(lines) * line_h + 2 * pad_by - 4
        if side == "q":
            bx = pad_x
            fill = BG_WELL
            stroke = "#2E3238"
            tcol = TEXT
            tail_r = "6"
            dot_col = MUTED
        else:
            bx = W - pad_x - bw
            fill = TANGERINE
            stroke = "#E0752D"
            tcol = "#0F1012"
            tail_r = "6"
            dot_col = "#0F1012"

        t_start = i * 2.25
        t_bubble = t_start + 0.85
        pct_s = (t_start / cycle) * 100.0
        pct_b = (t_bubble / cycle) * 100.0
        pct_end = 90.0
        pct_rst = 96.0

        bubble_css.append(
            f'@keyframes typ{i}{{0%,{max(0,pct_s-0.3):.2f}%{{opacity:0}}'
            f'{pct_s:.2f}%,{max(pct_s+0.2,pct_b-0.4):.2f}%{{opacity:1}}'
            f'{pct_b:.2f}%,100%{{opacity:0}}}}'
            f'@keyframes bub{i}{{0%,{max(0,pct_b-0.3):.2f}%{{opacity:0;transform:translateY(10px) scale(0.97)}}'
            f'{min(99,pct_b+1.4):.2f}%,{pct_end:.2f}%{{opacity:1;transform:translateY(0) scale(1)}}'
            f'{pct_rst:.2f}%,100%{{opacity:0;transform:translateY(-4px) scale(0.98)}}}}'
            f'.typ{i}{{animation:typ{i} {cycle}s ease infinite;opacity:0;}}'
            f'.bub{i}{{transform-box:fill-box;transform-origin:{"left" if side=="q" else "right"} bottom;animation:bub{i} {cycle}s cubic-bezier(.22,.9,.28,1) infinite;}}'
        )

        # Typing indicator pill (3 bouncing dots)
        tbx = pad_x if side == "q" else W - pad_x - 68
        tby = y + (bh - 36) / 2
        if not STATIC:
            bubble_els.append(
                f'<g class="typ{i} rm-hide">'
                f'<rect x="{tbx:.1f}" y="{tby:.1f}" width="68" height="36" rx="18" fill="{BG_WELL}" stroke="#2E3238" stroke-width="1"/>'
                f'<circle class="dot-b1" cx="{tbx+20:.1f}" cy="{tby+18:.1f}" r="4" fill="{MUTED}"/>'
                f'<circle class="dot-b2" cx="{tbx+34:.1f}" cy="{tby+18:.1f}" r="4" fill="{MUTED}"/>'
                f'<circle class="dot-b3" cx="{tbx+48:.1f}" cy="{tby+18:.1f}" r="4" fill="{MUTED}"/>'
                f'</g>'
            )

        # Message bubble with subtle corner notch on speaker side
        text_svg = []
        for li, lstr in enumerate(lines):
            ly = y + pad_by + 15 + li * line_h
            text_svg.append(
                f'<text x="{bx+pad_bx:.1f}" y="{ly:.1f}" font-family="Bricolage" font-weight="500" font-size="{font_sz}" fill="{tcol}">{esc(lstr)}</text>'
            )
        notch = (
            f'<rect x="{bx:.1f}" y="{y+bh-12:.1f}" width="14" height="12" rx="3" fill="{fill}"/>'
            if side == "q"
            else f'<rect x="{bx+bw-14:.1f}" y="{y+bh-12:.1f}" width="14" height="12" rx="3" fill="{fill}"/>'
        )
        bubble_els.append(
            f'<g class="bub{i} rm-show">'
            f'<rect x="{bx:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="16" fill="{fill}" stroke="{stroke}" stroke-width="1"/>'
            f'{notch}'
            f'{"".join(text_svg)}'
            f'</g>'
        )
        y += bh + 12

    style = f"""
    @keyframes dotBounce{{0%,60%,100%{{transform:translateY(0);opacity:0.45}}30%{{transform:translateY(-5px);opacity:1}}}}
    .dot-b1{{animation:dotBounce 0.9s ease-in-out infinite 0s;}}
    .dot-b2{{animation:dotBounce 0.9s ease-in-out infinite 0.16s;}}
    .dot-b3{{animation:dotBounce 0.9s ease-in-out infinite 0.32s;}}
    @keyframes onlinePulse{{0%,100%{{opacity:1}}50%{{opacity:0.5}}}}
    .online-dot{{animation:onlinePulse 2s ease-in-out infinite;}}
    {''.join(bubble_css)}
    """

    body = f"""
    <g clip-path="url(#chatInner)">
      <!-- Header bar -->
      <rect x="0" y="0" width="{W}" height="78" fill="{BG_ELEV}"/>
      <line x1="0" y1="78" x2="{W}" y2="78" stroke="{BORDER}" stroke-width="1.2"/>

      <!-- Mini avatar + online dot -->
      <image href="{data['avatar_uri']}" x="38" y="20" width="40" height="40" clip-path="url(#miniAvClip)" preserveAspectRatio="xMidYMid slice"/>
      <circle cx="58" cy="40" r="20" fill="none" stroke="{BORDER}" stroke-width="1.5"/>
      <circle class="online-dot" cx="72" cy="54" r="5.5" fill="{SAGE}" stroke="{BG_ELEV}" stroke-width="2"/>

      <text x="92" y="37" font-family="Bricolage" font-weight="700" font-size="17" fill="{TEXT}">{esc(PROFILE['name'])}</text>
      <text x="92" y="56" font-family="FragmentMono" font-size="12" fill="{SAGE}">online <tspan fill="{MUTED}">· usually replies in a commit</tspan></text>

      <!-- Right chrome label & warm dots -->
      <text x="{W-88}" y="44" text-anchor="end" font-family="FragmentMono" font-size="11" fill="{MUTED}">ABOUT.CHAT</text>
      <circle cx="{W-36}" cy="40" r="4.5" fill="{SAGE}"/>
      <circle cx="{W-52}" cy="40" r="4.5" fill="{BUTTER}"/>
      <circle cx="{W-68}" cy="40" r="4.5" fill="{TANGERINE}"/>

      <!-- Bubbles -->
      {''.join(bubble_els)}

      <!-- Bottom input bar -->
      <rect x="40" y="{H-60}" width="{W-80}" height="42" rx="21" fill="{BG_ELEV}" stroke="{BORDER}" stroke-width="1.2"/>
      <text x="62" y="{H-35}" font-family="FragmentMono" font-size="12.5" fill="{MUTED}">Message {esc(PROFILE['username'])} — always open to cool ideas...</text>
      <circle cx="{W-64}" cy="{H-39}" r="14" fill="{TANGERINE}"/>
      <path d="M{W-69} {H-39} L{W-59} {H-39} M{W-63} {H-44} L{W-58} {H-39} L{W-63} {H-34}" fill="none" stroke="{BG}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
    </g>
    """
    return build_svg(
        W, H, defs, style, body,
        font_specs=[("Bricolage", 500), ("Bricolage", 700), ("FragmentMono", 400)],
    )


# ---------------------------------------------------------------------------
# Card 03: Tech Stack — 36 tools on 3 tilted 3D rings (1280 x 540)
# ---------------------------------------------------------------------------
def render_tech_stack() -> str:
    W, H = 1280, 540
    centers_x = [232, 640, 1048]
    cy = 278
    rx, ry = 152.0, 52.0
    tilt_degs = [-13.0, 12.0, -13.0]
    ball_r = 24.5

    defs_parts = [
        f"""
        <radialGradient id="ballCream" cx="35%" cy="28%" r="72%">
          <stop offset="0%" stop-color="#FFFFFF"/>
          <stop offset="48%" stop-color="#F1EBE0"/>
          <stop offset="82%" stop-color="#D2C8B8"/>
          <stop offset="100%" stop-color="#B7AD9E"/>
        </radialGradient>
        <filter id="ballShadow" x="-40%" y="-40%" width="180%" height="190%">
          <feDropShadow dx="0" dy="5" stdDeviation="4" flood-color="#000000" flood-opacity="0.55"/>
        </filter>
        """
    ]

    ring_groups = []
    for ri, (ring, cx, tilt_deg) in enumerate(zip(TECH_RINGS, centers_x, tilt_degs)):
        col = ring["color"]
        dur = ring["dur"]
        direction = ring["dir"]
        items = ring["items"]
        n = len(items)
        tilt_rad = math.radians(tilt_deg)
        ct, st = math.cos(tilt_rad), math.sin(tilt_rad)

        defs_parts.append(
            f'<radialGradient id="coreGlow{ri}" cx="50%" cy="50%" r="50%">'
            f'<stop offset="0%" stop-color="{col}" stop-opacity="0.28"/>'
            f'<stop offset="100%" stop-color="{col}" stop-opacity="0"/>'
            f'</radialGradient>'
        )

        # Back and front halves of elliptical track (in ring local coords, then rotated)
        back_track = f'<path d="M {-rx:.1f} 0 A {rx:.1f} {ry:.1f} 0 0 1 {rx:.1f} 0" fill="none" stroke="{col}" stroke-opacity="0.28" stroke-width="2" stroke-dasharray="4 5"/>'
        front_track = f'<path d="M {rx:.1f} 0 A {rx:.1f} {ry:.1f} 0 0 1 {-rx:.1f} 0" fill="none" stroke="{col}" stroke-opacity="0.72" stroke-width="2.2"/>'

        # Compute SMIL keyframe tables (48 steps around full 2*pi orbit)
        steps = 48
        key_times = ";".join(f"{s / steps:.4f}" for s in range(steps + 1))

        back_balls = []
        front_balls = []

        for idx, slug in enumerate(items):
            info = ICONS[slug]
            logo_col = darken_for_cream(info["hex"])
            phase = (idx / n) * 2.0 * math.pi

            # Precompute local ellipse coords, scale, opacity for back vs front layers
            trans_vals = []
            scale_vals = []
            op_back_vals = []
            op_front_vals = []
            for s in range(steps + 1):
                theta = phase + direction * (s / steps) * 2.0 * math.pi
                ex = rx * math.cos(theta)
                ey = ry * math.sin(theta)
                # sin(theta) > 0 is front half (closest to viewer), < 0 is back half
                depth = (math.sin(theta) + 1.0) / 2.0  # 0 (back) .. 1 (front)
                sc = 0.68 + depth * 0.42  # 0.68 .. 1.10
                trans_vals.append(f"{ex:.1f} {ey:.1f}")
                scale_vals.append(f"{sc:.3f}")
                if math.sin(theta) >= 0:
                    op_front_vals.append(f"{0.78 + depth * 0.22:.2f}")
                    op_back_vals.append("0")
                else:
                    op_front_vals.append("0")
                    op_back_vals.append(f"{0.36 + depth * 0.42:.2f}")

            ball_art = (
                f'<circle cx="0" cy="0" r="{ball_r}" fill="url(#ballCream)" stroke="#FFFFFF" stroke-opacity="0.35" stroke-width="0.9"/>'
                f'<ellipse cx="-7" cy="-9" rx="8.5" ry="4.5" transform="rotate(-28 -7 -9)" fill="#FFFFFF" opacity="0.65"/>'
                f'{icon_svg(slug, -12.5, -12.5, 25, fill=logo_col)}'
            )

            if STATIC:
                # Render settled static ring position
                theta = phase + 0.2
                ex = rx * math.cos(theta)
                ey = ry * math.sin(theta)
                depth = (math.sin(theta) + 1.0) / 2.0
                sc = 0.68 + depth * 0.42
                op = 0.48 + depth * 0.52
                el = (
                    f'<g transform="translate({ex:.1f},{ey:.1f}) rotate({-tilt_deg:.1f}) scale({sc:.3f})" '
                    f'opacity="{op:.2f}" filter="url(#ballShadow)">{ball_art}</g>'
                )
                if math.sin(theta) >= 0:
                    front_balls.append(el)
                else:
                    back_balls.append(el)
            else:
                tv = ";".join(trans_vals)
                sv = ";".join(scale_vals)
                ob = ";".join(op_back_vals)
                of = ";".join(op_front_vals)
                # Notice: counter-rotate each ball by -tilt_deg so logos stay upright!
                back_balls.append(
                    f'<g>'
                    f'<animateTransform attributeName="transform" type="translate" values="{tv}" keyTimes="{key_times}" dur="{dur}s" repeatCount="indefinite"/>'
                    f'<animate attributeName="opacity" values="{ob}" keyTimes="{key_times}" calcMode="discrete" dur="{dur}s" repeatCount="indefinite"/>'
                    f'<g transform="rotate({-tilt_deg:.1f})"><g filter="url(#ballShadow)">'
                    f'<animateTransform attributeName="transform" type="scale" values="{sv}" keyTimes="{key_times}" dur="{dur}s" repeatCount="indefinite"/>'
                    f'{ball_art}</g></g></g>'
                )
                front_balls.append(
                    f'<g>'
                    f'<animateTransform attributeName="transform" type="translate" values="{tv}" keyTimes="{key_times}" dur="{dur}s" repeatCount="indefinite"/>'
                    f'<animate attributeName="opacity" values="{of}" keyTimes="{key_times}" calcMode="discrete" dur="{dur}s" repeatCount="indefinite"/>'
                    f'<g transform="rotate({-tilt_deg:.1f})"><g filter="url(#ballShadow)">'
                    f'<animateTransform attributeName="transform" type="scale" values="{sv}" keyTimes="{key_times}" dur="{dur}s" repeatCount="indefinite"/>'
                    f'{ball_art}</g></g></g>'
                )

        # Ring title in small coloured mono text above each ring
        title = ring["title"]
        tw = FM.width(title, "FragmentMono", 400, 12.0, 1.4)
        # Compact 2-row readable legend below each ring
        names = [ICONS[s]["title"] for s in items]
        row1 = " · ".join(names[:6])
        row2 = " · ".join(names[6:])

        ring_groups.append(f"""
        <!-- Ring {ri+1}: {esc(title)} -->
        <text x="{cx}" y="138" text-anchor="middle" font-family="FragmentMono" font-size="12" letter-spacing="1.4" fill="{col}">{esc(title)}</text>
        <line x1="{cx - tw/2:.1f}" y1="146" x2="{cx + tw/2:.1f}" y2="146" stroke="{col}" stroke-opacity="0.45" stroke-width="1.2"/>

        <ellipse cx="{cx}" cy="{cy}" rx="98" ry="98" fill="url(#coreGlow{ri})"/>

        <g transform="translate({cx},{cy}) rotate({tilt_deg:.1f})">
          {back_track}
          {''.join(back_balls)}
        </g>

        <!-- Central glossy pedestal emblem (occludes back half, sits behind front half!) -->
        <circle cx="{cx}" cy="{cy}" r="36" fill="{BG_ELEV}" stroke="{col}" stroke-opacity="0.55" stroke-width="1.8"/>
        <circle cx="{cx}" cy="{cy}" r="28" fill="{BG_WELL}" stroke="{BORDER}" stroke-width="1"/>
        <text x="{cx}" y="{cy+6}" text-anchor="middle" font-family="Bricolage" font-weight="800" font-size="17" letter-spacing="0.6" fill="{col}">{esc(ring['core'])}</text>

        <g transform="translate({cx},{cy}) rotate({tilt_deg:.1f})">
          {front_track}
          {''.join(front_balls)}
        </g>

        <!-- Readable tool legend -->
        <rect x="{cx-190}" y="418" width="380" height="72" rx="12" fill="{BG_ELEV}" stroke="{BORDER}" stroke-width="1"/>
        <text x="{cx}" y="446" text-anchor="middle" font-family="FragmentMono" font-size="9.7" fill="{TEXT}">{esc(row1)}</text>
        <text x="{cx}" y="470" text-anchor="middle" font-family="FragmentMono" font-size="9.7" fill="{MUTED}">{esc(row2)}</text>
        """)

    # Subtle vertical dividers between rings
    dividers = (
        f'<line x1="436" y1="128" x2="436" y2="490" stroke="{BORDER}" stroke-width="1" stroke-dasharray="3 5"/>'
        f'<line x1="844" y1="128" x2="844" y2="490" stroke="{BORDER}" stroke-width="1" stroke-dasharray="3 5"/>'
    )

    body = f"""
    <text x="40" y="50" font-family="FragmentMono" font-size="11.5" letter-spacing="1.6" fill="{TANGERINE}">TECH STACK</text>
    <text x="40" y="84" font-family="Bricolage" font-weight="800" font-size="30" fill="{TEXT}">36 Tools in 3D Orbit</text>
    <text x="{W-40}" y="68" text-anchor="end" font-family="FragmentMono" font-size="12" fill="{MUTED}">3 tilted orbital rings · counter-rotating</text>
    <line x1="40" y1="102" x2="{W-40}" y2="102" stroke="{BORDER}" stroke-width="1"/>

    {dividers}
    {''.join(ring_groups)}

    <text x="{W/2:.0f}" y="518" text-anchor="middle" font-family="FragmentMono" font-size="10.5" fill="{MUTED}">Hover your eyes on the front arc · logos rendered from simple-icons with cream 3D lighting</text>
    """
    return build_svg(
        W, H, "".join(defs_parts), "", body,
        font_specs=[("Bricolage", 700), ("Bricolage", 800), ("FragmentMono", 400)],
    )


# ---------------------------------------------------------------------------
# Card 04: GitHub Stats — Isometric 3D Bars + Gold Rank Coin (630 x 380)
# ---------------------------------------------------------------------------
def compute_rank(data: dict[str, Any]) -> tuple[str, int, str]:
    score = (
        data["commits"] * 0.45
        + data["yearly_contributions"] * 0.40
        + data["stars"] * 18
        + data["prs"] * 22
        + data["followers"] * 14
        + data["repos"] * 12
        + data["years"] * 25
    )
    if score >= 1800:
        return "S", min(99, int(score / 22)), "Top 5%"
    if score >= 1100:
        return "A+", 88, "Top 12%"
    if score >= 650:
        return "A", 78, "Top 22%"
    if score >= 350:
        return "A-", 68, "Top 35%"
    if score >= 180:
        return "B+", 58, "Top 50%"
    return "B", 45, "Rising"


def shade_hex(h: str, factor: float) -> str:
    r, g, b = hex_to_rgb(h)
    return rgb_to_hex(int(r * factor), int(g * factor), int(b * factor))


def render_stats(data: dict[str, Any]) -> str:
    W, H = 630, 380
    metrics = [
        ("Commits", data["commits"], TANGERINE),
        ("Contribs", data["yearly_contributions"], BUTTER),
        ("Repos", data["repos"], SAGE),
        ("Stars", data["stars"], BLUSH),
        ("PRs", data["prs"], "#D9BFA0"),
    ]
    max_log = max(math.log10(m[1] + 2) for m in metrics)

    # Draw subtle isometric floor plane under the 5 bars
    floor_lines = []
    for k in range(4):
        fy = 278 + k * 16
        floor_lines.append(
            f'<line x1="36" y1="{fy}" x2="404" y2="{fy}" stroke="{BORDER}" stroke-width="0.9" stroke-opacity="0.7"/>'
        )
    for k in range(7):
        fx = 44 + k * 58
        floor_lines.append(
            f'<line x1="{fx}" y1="274" x2="{fx-22}" y2="332" stroke="{BORDER}" stroke-width="0.9" stroke-opacity="0.5"/>'
        )

    bar_els = []
    css_parts = []
    bw = 36.0
    dx = 14.0
    dy = 10.0
    base_y = 296.0
    start_x = 58.0
    gap = 68.0
    max_h = 152.0

    for i, (label, val, col) in enumerate(metrics):
        bx = start_x + i * gap
        bh = max(24.0, (math.log10(val + 2) / max_log) * max_h)
        top_c = col
        front_c = shade_hex(col, 0.78)
        side_c = shade_hex(col, 0.56)

        y_top = base_y - bh
        # Front face
        front_pts = f"{bx:.1f},{y_top:.1f} {bx+bw:.1f},{y_top:.1f} {bx+bw:.1f},{base_y:.1f} {bx:.1f},{base_y:.1f}"
        # Top face
        top_pts = f"{bx:.1f},{y_top:.1f} {bx+dx:.1f},{y_top-dy:.1f} {bx+bw+dx:.1f},{y_top-dy:.1f} {bx+bw:.1f},{y_top:.1f}"
        # Right side face
        side_pts = f"{bx+bw:.1f},{y_top:.1f} {bx+bw+dx:.1f},{y_top-dy:.1f} {bx+bw+dx:.1f},{base_y-dy:.1f} {bx+bw:.1f},{base_y:.1f}"

        delay = i * 0.14
        css_parts.append(
            f'@keyframes barGrow{i}{{0%{{transform:scaleY(0.04);opacity:0.2}}22%,86%{{transform:scaleY(1);opacity:1}}100%{{transform:scaleY(0.04);opacity:0.2}}}}'
            f'@keyframes valPop{i}{{0%,16%{{opacity:0;transform:translateY(8px)}}26%,84%{{opacity:1;transform:translateY(0)}}96%,100%{{opacity:0;transform:translateY(8px)}}}}'
            f'.bgrow{i}{{transform-origin:{bx:.1f}px {base_y:.1f}px;animation:barGrow{i} 7s cubic-bezier(.22,.88,.28,1) infinite {delay:.2f}s;}}'
            f'.vpop{i}{{animation:valPop{i} 7s ease infinite {delay:.2f}s;}}'
        )

        bar_els.append(f"""
        <g class="bgrow{i} rm-show">
          <polygon points="{front_pts}" fill="{front_c}"/>
          <polygon points="{side_pts}" fill="{side_c}"/>
          <polygon points="{top_pts}" fill="{top_c}"/>
          <line x1="{bx:.1f}" y1="{y_top:.1f}" x2="{bx+bw:.1f}" y2="{y_top:.1f}" stroke="#FFFFFF" stroke-opacity="0.35" stroke-width="1"/>
        </g>
        <g class="vpop{i} rm-show">
          <text x="{bx + bw/2 + dx/2:.1f}" y="{y_top - dy - 10:.1f}" text-anchor="middle" font-family="Bricolage" font-weight="700" font-size="14" fill="{TEXT}">{esc(fmt_num(val))}</text>
        </g>
        <text x="{bx + bw/2:.1f}" y="{base_y + 24:.1f}" text-anchor="middle" font-family="FragmentMono" font-size="10.5" fill="{MUTED}">{esc(label)}</text>
        """)

    # Gold 3D rank coin on right side
    rank, pct, tier_label = compute_rank(data)
    coin_cx, coin_cy, coin_r = 508, 212, 70

    defs = f"""
    <radialGradient id="goldFace" cx="38%" cy="32%" r="68%">
      <stop offset="0%" stop-color="#FFF6C4"/>
      <stop offset="45%" stop-color="{BUTTER}"/>
      <stop offset="82%" stop-color="#D98B1E"/>
      <stop offset="100%" stop-color="#8A4F0B"/>
    </radialGradient>
    <linearGradient id="goldRim" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#7A4409"/>
      <stop offset="30%" stop-color="{BUTTER}"/>
      <stop offset="55%" stop-color="#FFF6C4"/>
      <stop offset="80%" stop-color="#C97E17"/>
      <stop offset="100%" stop-color="#6B3A07"/>
    </linearGradient>
    <radialGradient id="coinAura" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{BUTTER}" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="{BUTTER}" stop-opacity="0"/>
    </radialGradient>
    """

    style = f"""
    @keyframes coinFlip{{
      0%,64%{{transform:scaleX(1);}}
      74%{{transform:scaleX(0.08);}}
      84%,100%{{transform:scaleX(1);}}
    }}
    .coin-flip{{transform-origin:{coin_cx}px {coin_cy}px;animation:coinFlip 6s ease-in-out infinite;}}
    {''.join(css_parts)}
    """

    body = f"""
    <text x="32" y="46" font-family="FragmentMono" font-size="11" letter-spacing="1.4" fill="{TANGERINE}">GITHUB STATS</text>
    <text x="32" y="76" font-family="Bricolage" font-weight="800" font-size="24" fill="{TEXT}">Activity Snapshot</text>
    <text x="{W-32}" y="52" text-anchor="end" font-family="FragmentMono" font-size="10.5" fill="{MUTED}">log-scaled 3D bars</text>
    <line x1="32" y1="92" x2="{W-32}" y2="92" stroke="{BORDER}" stroke-width="1"/>

    <!-- Isometric floor -->
    {''.join(floor_lines)}

    <!-- 3D Bars -->
    {''.join(bar_els)}

    <!-- Separator -->
    <line x1="414" y1="114" x2="414" y2="338" stroke="{BORDER}" stroke-width="1" stroke-dasharray="3 5"/>

    <!-- Gold 3D Rank Coin -->
    <circle cx="{coin_cx}" cy="{coin_cy}" r="96" fill="url(#coinAura)"/>
    <ellipse cx="{coin_cx}" cy="{coin_cy+84}" rx="54" ry="10" fill="#000000" opacity="0.42"/>
    <g class="coin-flip">
      <circle cx="{coin_cx+6}" cy="{coin_cy+4}" r="{coin_r}" fill="url(#goldRim)"/>
      <circle cx="{coin_cx}" cy="{coin_cy}" r="{coin_r}" fill="url(#goldFace)" stroke="#FFF0B0" stroke-width="2"/>
      <circle cx="{coin_cx}" cy="{coin_cy}" r="{coin_r-11}" fill="none" stroke="#8A4F0B" stroke-opacity="0.55" stroke-width="1.6" stroke-dasharray="4 3"/>
      <text x="{coin_cx}" y="{coin_cy+18}" text-anchor="middle" font-family="Bricolage" font-weight="800" font-size="56" fill="#2A1803">{esc(rank)}</text>
      <text x="{coin_cx}" y="{coin_cy+39}" text-anchor="middle" font-family="FragmentMono" font-size="10.5" letter-spacing="1.2" fill="#4A2C06">RANK</text>
    </g>

    <text x="{coin_cx}" y="318" text-anchor="middle" font-family="Bricolage" font-weight="700" font-size="14" fill="{BUTTER}">{esc(tier_label)}</text>
    <text x="{coin_cx}" y="338" text-anchor="middle" font-family="FragmentMono" font-size="10.5" fill="{MUTED}">Followers: {data['followers']} · {data['years']}y</text>

    <text x="32" y="{H-18}" font-family="FragmentMono" font-size="10.5" fill="{MUTED}">Issues: {data['issues']} · Contributed to: {data['contributed_to']} repos</text>
    """
    return build_svg(
        W, H, defs, style, body,
        font_specs=[("Bricolage", 700), ("Bricolage", 800), ("FragmentMono", 400)],
    )


# ---------------------------------------------------------------------------
# Card 05: Most Used Languages — Tilted 3D Donut (630 x 380)
# ---------------------------------------------------------------------------
def render_languages(data: dict[str, Any]) -> str:
    W, H = 630, 380
    lb = data["lang_bytes"]
    sorted_langs = sorted(lb.items(), key=lambda x: x[1], reverse=True)
    top = sorted_langs[:5]
    if len(sorted_langs) > 5:
        other_b = sum(v for _, v in sorted_langs[5:])
        top.append(("Other", other_b))
    total_b = sum(v for _, v in top) or 1

    # Assign harmonious warm colors
    slices = []
    for i, (name, val) in enumerate(top):
        col = LANG_COLORS.get(name, FALLBACK_LANG_PALETTE[i % len(FALLBACK_LANG_PALETTE)])
        slices.append((name, val, (val / total_b) * 100.0, col))

    # Tilted 3D donut geometry
    cx, cy = 192.0, 212.0
    Rx, Ry = 122.0, 62.0
    rx, ry = 64.0, 33.0
    depth = 26.0

    def ell_pt(a: float, ax: float, ay: float, yoff: float = 0.0) -> tuple[float, float]:
        return cx + ax * math.cos(a), cy + ay * math.sin(a) + yoff

    # Build slice paths (start at front-ish -70 deg for great visual drama)
    angle = math.radians(-110)
    slice_data = []
    for i, (name, val, pct, col) in enumerate(slices):
        sweep = (val / total_b) * 2.0 * math.pi
        a0, a1 = angle, angle + sweep
        angle = a1
        slice_data.append((i, name, pct, col, a0, a1))

    # Helper to draw extruded side wall for front-facing sub-arc (sin(theta) > 0)
    def front_arc_segments(a0: float, a1: float, ax: float, ay: float) -> list[tuple[float, float]]:
        steps = max(2, int((a1 - a0) / 0.08))
        pts = []
        for s in range(steps + 1):
            a = a0 + (a1 - a0) * (s / steps)
            pts.append(a)
        segs = []
        cur_start = None
        prev = None
        for a in pts:
            if math.sin(a) >= -0.01:
                if cur_start is None:
                    cur_start = a
                prev = a
            else:
                if cur_start is not None and prev is not None and prev - cur_start > 0.02:
                    segs.append((cur_start, prev))
                cur_start = None
        if cur_start is not None and prev is not None and prev - cur_start > 0.02:
            segs.append((cur_start, prev))
        return segs

    css_parts = []
    # Sort draw order so back slices render first (lowest mean sin), top slice highlighted
    def slice_depth_key(item: tuple) -> float:
        a0, a1 = item[4], item[5]
        return math.sin((a0 + a1) / 2.0)

    rendered_slices = []
    for i, name, pct, col, a0, a1 in sorted(slice_data, key=slice_depth_key):
        dark_wall = shade_hex(col, 0.56)
        inner_wall = shade_hex(col, 0.42)
        large = 1 if (a1 - a0) > math.pi else 0
        ox0, oy0 = ell_pt(a0, Rx, Ry)
        ox1, oy1 = ell_pt(a1, Rx, Ry)
        ix1, iy1 = ell_pt(a1, rx, ry)
        ix0, iy0 = ell_pt(a0, rx, ry)
        top_d = (
            f"M {ox0:.2f} {oy0:.2f} "
            f"A {Rx:.1f} {Ry:.1f} 0 {large} 1 {ox1:.2f} {oy1:.2f} "
            f"L {ix1:.2f} {iy1:.2f} "
            f"A {rx:.1f} {ry:.1f} 0 {large} 0 {ix0:.2f} {iy0:.2f} Z"
        )
        walls = []
        # Outer front walls
        for sa, sb in front_arc_segments(a0, a1, Rx, Ry):
            sl = 1 if (sb - sa) > math.pi else 0
            p0x, p0y = ell_pt(sa, Rx, Ry, 0)
            p1x, p1y = ell_pt(sb, Rx, Ry, 0)
            b1x, b1y = ell_pt(sb, Rx, Ry, depth)
            b0x, b0y = ell_pt(sa, Rx, Ry, depth)
            wd = (
                f"M {p0x:.2f} {p0y:.2f} A {Rx:.1f} {Ry:.1f} 0 {sl} 1 {p1x:.2f} {p1y:.2f} "
                f"L {b1x:.2f} {b1y:.2f} A {Rx:.1f} {Ry:.1f} 0 {sl} 0 {b0x:.2f} {b0y:.2f} Z"
            )
            walls.append(f'<path d="{wd}" fill="{dark_wall}"/>')
        # Inner back wall visible through the hole (sin < 0)
        steps = max(2, int((a1 - a0) / 0.1))
        back_pts = [a0 + (a1 - a0) * (s / steps) for s in range(steps + 1) if math.sin(a0 + (a1 - a0) * (s / steps)) < 0]
        if len(back_pts) >= 2:
            ba, bb = back_pts[0], back_pts[-1]
            bl = 1 if (bb - ba) > math.pi else 0
            q0x, q0y = ell_pt(ba, rx, ry, 0)
            q1x, q1y = ell_pt(bb, rx, ry, 0)
            qb1x, qb1y = ell_pt(bb, rx, ry, depth)
            qb0x, qb0y = ell_pt(ba, rx, ry, depth)
            iwd = (
                f"M {q0x:.2f} {q0y:.2f} A {rx:.1f} {ry:.1f} 0 {bl} 1 {q1x:.2f} {q1y:.2f} "
                f"L {qb1x:.2f} {qb1y:.2f} A {rx:.1f} {ry:.1f} 0 {bl} 0 {qb0x:.2f} {qb0y:.2f} Z"
            )
            walls.append(f'<path d="{iwd}" fill="{inner_wall}"/>')

        if i == 0:
            # Top language drops in & lifts on loop!
            css_parts.append(
                '@keyframes topLift{0%{transform:translateY(-28px);opacity:0}18%{transform:translateY(0);opacity:1}'
                '36%,68%{transform:translateY(-7px);opacity:1}84%,100%{transform:translateY(0);opacity:1}}'
                '.sdrop0{animation:topLift 6s cubic-bezier(.22,.9,.28,1) infinite;}'
            )
            lift_y = 'transform="translate(0,-7)"' if STATIC else ""
        else:
            delay = i * 0.12
            css_parts.append(
                f'@keyframes sDrop{i}{{0%{{transform:translateY(-22px);opacity:0}}18%,100%{{transform:translateY(0);opacity:1}}}}'
                f'.sdrop{i}{{animation:sDrop{i} 6s cubic-bezier(.22,.9,.28,1) infinite {delay:.2f}s;}}'
            )
            lift_y = ""

        rendered_slices.append(
            f'<g class="sdrop{i} rm-show" {lift_y}>'
            f'{"".join(walls)}'
            f'<path d="{top_d}" fill="{col}" stroke="{BG}" stroke-width="1"/>'
            f'</g>'
        )

    # Legend on the right
    leg_x = 356
    leg_y = 128
    leg_els = []
    for i, (name, val, pct, col) in enumerate(slices):
        yy = leg_y + i * 38
        bar_w = max(8.0, (pct / 100.0) * 184.0)
        leg_els.append(f"""
        <rect x="{leg_x}" y="{yy}" width="12" height="12" rx="3" fill="{col}"/>
        <text x="{leg_x+20}" y="{yy+10.5}" font-family="Bricolage" font-weight="700" font-size="13.5" fill="{TEXT}">{esc(name)}</text>
        <text x="{W-32}" y="{yy+10.5}" text-anchor="end" font-family="FragmentMono" font-size="12" fill="{col}">{pct:.1f}%</text>
        <rect x="{leg_x+20}" y="{yy+18}" width="222" height="5" rx="2.5" fill="{BG_WELL}"/>
        <rect x="{leg_x+20}" y="{yy+18}" width="{bar_w*1.2:.1f}" height="5" rx="2.5" fill="{col}"/>
        """)

    top_name, _, top_pct, top_col = slices[0]
    body = f"""
    <text x="32" y="46" font-family="FragmentMono" font-size="11" letter-spacing="1.4" fill="{SAGE}">MOST USED LANGUAGES</text>
    <text x="32" y="76" font-family="Bricolage" font-weight="800" font-size="24" fill="{TEXT}">Code Composition</text>
    <text x="{W-32}" y="52" text-anchor="end" font-family="FragmentMono" font-size="10.5" fill="{MUTED}">by repo bytes</text>
    <line x1="32" y1="92" x2="{W-32}" y2="92" stroke="{BORDER}" stroke-width="1"/>

    <!-- Floor shadow -->
    <ellipse cx="{cx}" cy="{cy+depth+14}" rx="{Rx+8}" ry="{Ry+4}" fill="#000000" opacity="0.38"/>

    <!-- 3D Extruded Donut -->
    {''.join(rendered_slices)}

    <!-- Center floating readout -->
    <rect x="{cx-46}" y="{cy-8}" width="92" height="36" rx="10" fill="{BG}" fill-opacity="0.88"/>
    <text x="{cx}" y="{cy+8}" text-anchor="middle" font-family="Bricolage" font-weight="800" font-size="18" fill="{TEXT}">{top_pct:.0f}%</text>
    <text x="{cx}" y="{cy+22}" text-anchor="middle" font-family="FragmentMono" font-size="9.5" fill="{top_col}">{esc(top_name)}</text>

    <!-- Legend -->
    {''.join(leg_els)}
    <text x="32" y="{H-18}" font-family="FragmentMono" font-size="10.5" fill="{MUTED}">Top language: {esc(top_name)} · {len(sorted_langs)} total detected</text>
    """
    return build_svg(
        W, H, "", "".join(css_parts), body,
        font_specs=[("Bricolage", 700), ("Bricolage", 800), ("FragmentMono", 400)],
    )


# ---------------------------------------------------------------------------
# Card 06: Streak Card (1280 x 226)
# ---------------------------------------------------------------------------
def render_streak(data: dict[str, Any]) -> str:
    W, H = 1280, 226
    sk = data["streaks"]
    ring_r = 64
    circ = 2 * math.pi * ring_r
    progress = min(1.0, max(0.08, sk["current"] / max(sk["longest"], 7)))
    dash_off = circ * (1 - progress)

    defs = f"""
    <linearGradient id="streakRing" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{BUTTER}"/>
      <stop offset="100%" stop-color="{TANGERINE}"/>
    </linearGradient>
    <radialGradient id="flameGlow" cx="50%" cy="60%" r="55%">
      <stop offset="0%" stop-color="{TANGERINE}" stop-opacity="0.45"/>
      <stop offset="100%" stop-color="{TANGERINE}" stop-opacity="0"/>
    </radialGradient>
    """
    style = f"""
    @keyframes flameFlicker{{
      0%,100%{{transform:scale(1) rotate(0deg);}}
      33%{{transform:scale(1.08,0.95) rotate(-3deg);}}
      66%{{transform:scale(0.95,1.09) rotate(3deg);}}
    }}
    .flame{{transform-box:fill-box;transform-origin:center bottom;animation:flameFlicker 1.2s ease-in-out infinite;}}
    @keyframes ringDraw{{
      0%{{stroke-dashoffset:{circ:.1f};}}
      30%,88%{{stroke-dashoffset:{dash_off:.1f};}}
      100%{{stroke-dashoffset:{circ:.1f};}}
    }}
    .s-ring{{animation:ringDraw 6s cubic-bezier(.22,.9,.28,1) infinite;}}
    """

    flame = (
        f'<g class="flame">'
        f'<path d="M640 24c4 9 13 13 13 24 0 8-6 14-13 14s-13-6-13-14c0-5 2-9 5-12 0 4 3 6 4 6 0-7 2-13 4-18z" fill="{TANGERINE}"/>'
        f'<path d="M640 37c2 4 6 7 6 12 0 4-3 7-6 7s-6-3-6-7c0-3 2-5 3-6 0 2 1 3 2 3 0-4 0-7 1-9z" fill="{BUTTER}"/>'
        f'</g>'
    )

    body = f"""
    <!-- Dividers -->
    <line x1="426" y1="36" x2="426" y2="{H-36}" stroke="{BORDER}" stroke-width="1.2"/>
    <line x1="854" y1="36" x2="854" y2="{H-36}" stroke="{BORDER}" stroke-width="1.2"/>

    <!-- Left: Total Contributions -->
    <text x="213" y="68" text-anchor="middle" font-family="FragmentMono" font-size="11.5" letter-spacing="1.4" fill="{MUTED}">TOTAL CONTRIBUTIONS</text>
    <text x="213" y="132" text-anchor="middle" font-family="Bricolage" font-weight="800" font-size="56" fill="{TEXT}">{esc(fmt_num(sk['total']))}</text>
    <text x="213" y="166" text-anchor="middle" font-family="FragmentMono" font-size="12" fill="{SAGE}">{esc(sk['range_label'])}</text>

    <!-- Center: Current Streak with animated flame + progress ring -->
    <circle cx="640" cy="48" r="28" fill="url(#flameGlow)"/>
    <circle cx="640" cy="112" r="{ring_r}" fill="none" stroke="{BG_WELL}" stroke-width="8"/>
    <circle class="s-ring" cx="640" cy="112" r="{ring_r}" fill="none" stroke="url(#streakRing)" stroke-width="8"
            stroke-linecap="round" stroke-dasharray="{circ:.1f}" stroke-dashoffset="{dash_off:.1f}"
            transform="rotate(-90 640 112)"/>
    <!-- Gap behind flame -->
    <circle cx="640" cy="48" r="18" fill="{BG}"/>
    {flame}
    <text x="640" y="124" text-anchor="middle" font-family="Bricolage" font-weight="800" font-size="44" fill="{TANGERINE}">{sk['current']}</text>
    <text x="640" y="146" text-anchor="middle" font-family="FragmentMono" font-size="10.5" letter-spacing="1" fill="{TEXT}">CURRENT</text>
    <text x="640" y="198" text-anchor="middle" font-family="FragmentMono" font-size="11.5" fill="{BUTTER}">{esc(sk['current_range'])}</text>

    <!-- Right: Longest Streak -->
    <text x="1067" y="68" text-anchor="middle" font-family="FragmentMono" font-size="11.5" letter-spacing="1.4" fill="{MUTED}">LONGEST STREAK</text>
    <text x="1067" y="132" text-anchor="middle" font-family="Bricolage" font-weight="800" font-size="56" fill="{SAGE}">{sk['longest']}</text>
    <text x="1067" y="166" text-anchor="middle" font-family="FragmentMono" font-size="12" fill="{MUTED}">{esc(sk['longest_range'])}</text>
    """
    return build_svg(
        W, H, defs, style, body,
        font_specs=[("Bricolage", 700), ("Bricolage", 800), ("FragmentMono", 400)],
    )


# ---------------------------------------------------------------------------
# Card 07: Contribution Tetris with Gantry Crane (1280 x 376)
# ---------------------------------------------------------------------------
def render_tetris(data: dict[str, Any]) -> str:
    W, H = 1280, 390
    days = sorted(data["days"], key=lambda d: d["date"])
    if not days:
        days = sample_calendar()

    # Align columns to Sunday=0..Saturday=6 (53 columns max)
    first_dt = dt.date.fromisoformat(days[0]["date"])
    # Python weekday: Mon=0..Sun=6 -> Sunday=0
    first_sun_offset = (first_dt.weekday() + 1) % 7
    grid: list[list[dict[str, Any] | None]] = [[None for _ in range(7)] for _ in range(53)]
    for d in days:
        cur_dt = dt.date.fromisoformat(d["date"])
        idx = (cur_dt - first_dt).days + first_sun_offset
        col = idx // 7
        row = idx % 7
        if 0 <= col < 53 and 0 <= row < 7:
            grid[col][row] = d

    cell = 17.5
    gap = 4.0
    step = cell + gap  # 21.5
    gx = 104.0
    gy = 166.0
    grid_w = 53 * step - gap

    # Month labels (detect month changes across columns)
    month_labels = []
    last_m = None
    last_mx = -999.0
    for c in range(53):
        first_valid = next((grid[c][r] for r in range(7) if grid[c][r] is not None), None)
        if not first_valid:
            continue
        m_dt = dt.date.fromisoformat(first_valid["date"])
        if m_dt.month != last_m:
            lx = gx + c * step
            if lx - last_mx > 46:
                month_labels.append(
                    f'<text x="{lx:.1f}" y="{gy-12:.1f}" font-family="FragmentMono" font-size="10.5" fill="{MUTED}">{m_dt.strftime("%b")}</text>'
                )
                last_mx = lx
            last_m = m_dt.month

    weekday_labels = (
        f'<text x="{gx-12:.1f}" y="{gy + 1*step + 12.5:.1f}" text-anchor="end" font-family="FragmentMono" font-size="10.5" fill="{MUTED}">Mon</text>'
        f'<text x="{gx-12:.1f}" y="{gy + 3*step + 12.5:.1f}" text-anchor="end" font-family="FragmentMono" font-size="10.5" fill="{MUTED}">Wed</text>'
        f'<text x="{gx-12:.1f}" y="{gy + 5*step + 12.5:.1f}" text-anchor="end" font-family="FragmentMono" font-size="10.5" fill="{MUTED}">Fri</text>'
    )

    busiest = data["streaks"]["busiest"]
    today_iso = days[-1]["date"]

    # Render cells + mask cells for light sweep!
    cycle = 16.0
    active_cells = []
    mask_cells = []
    col_css = []
    busy_xy = (gx, gy)
    today_xy = (gx, gy)

    for c in range(53):
        # Drop timing for column c across 0..56% of 16s loop
        drop_pct = 3.0 + (c / 52.0) * 52.0
        col_css.append(
            f'@keyframes tc{c}{{0%,{drop_pct:.2f}%{{transform:translateY(-86px);opacity:0}}'
            f'{drop_pct+3.2:.2f}%{{transform:translateY(4px);opacity:1}}'
            f'{drop_pct+5.0:.2f}%{{transform:translateY(0px);opacity:1}}'
            f'80%{{transform:translateY(0px) scale(1);opacity:1}}'
            f'90%{{transform:translateY(0px) scale(1.22);opacity:0.9}}'
            f'96%,100%{{transform:translateY(0px) scale(0.08);opacity:0}}}}'
            f'.tcol{c}{{transform-box:fill-box;transform-origin:center;animation:tc{c} {cycle}s cubic-bezier(.24,.9,.32,1) infinite;}}'
        )
        for r in range(7):
            d = grid[c][r]
            if d is None:
                continue
            cx = gx + c * step
            cy = gy + r * step
            lvl = max(0, min(5, d["level"]))
            fill = HEAT[lvl]
            if d["date"] == busiest["date"]:
                busy_xy = (cx, cy)
            if d["date"] == today_iso:
                today_xy = (cx, cy)
            if d["count"] > 0:
                mask_cells.append(f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell:.1f}" height="{cell:.1f}" rx="3.5" fill="#FFFFFF"/>')
            active_cells.append(
                f'<rect class="tcol{c} rm-show" x="{cx:.1f}" y="{cy:.1f}" width="{cell:.1f}" height="{cell:.1f}" rx="3.5" fill="{fill}"/>'
            )

    # Gantry crane synced across all 53 columns (3% -> 55% of 16s loop)
    crane_x_start = gx + cell / 2
    crane_x_end = gx + 52 * step + cell / 2
    rail_y = 92.0

    # Busiest day tooltip positioned safely above grid, clamped horizontally
    bt_txt = f"Peak: {busiest['count']} on {dt.date.fromisoformat(busiest['date']).strftime('%b %d')}"
    bt_w = FM.width(bt_txt, "FragmentMono", 400, 10.5) + 18
    bt_x = max(gx, min(W - 40 - bt_w, busy_xy[0] + cell / 2 - bt_w / 2))
    bt_y = gy - 50

    # Today pulsing ring
    today_ring = (
        f'<rect class="today-pulse" x="{today_xy[0]-2:.1f}" y="{today_xy[1]-2:.1f}" '
        f'width="{cell+4:.1f}" height="{cell+4:.1f}" rx="5" fill="none" stroke="{BUTTER}" stroke-width="2"/>'
    )

    # Legend (Less -> More)
    leg_x = W - 44 - 166
    leg_y = H - 34
    leg_sq = [
        f'<rect x="{leg_x + 38 + i*17}" y="{leg_y-9}" width="12" height="12" rx="2.5" fill="{col}"/>'
        for i, col in enumerate(HEAT)
    ]

    defs = f"""
    <mask id="heatMask">{''.join(mask_cells)}</mask>
    <linearGradient id="tetrisSweep" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.48"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    """

    style = f"""
    @keyframes craneRide{{
      0%,2%{{transform:translateX({crane_x_start:.1f}px);}}
      56%,76%{{transform:translateX({crane_x_end:.1f}px);}}
      94%,100%{{transform:translateX({crane_x_start:.1f}px);}}
    }}
    .crane{{animation:craneRide {cycle}s linear infinite;}}
    @keyframes cableDrop{{
      0%,100%{{transform:scaleY(1);}}
      50%{{transform:scaleY(1.42);}}
    }}
    .crane-cable{{transform-origin:0px {rail_y+12:.1f}px;animation:cableDrop 0.34s ease-in-out infinite;}}
    @keyframes sweepPass{{
      0%,60%{{transform:translateX(-180px);opacity:0;}}
      62%{{opacity:1;}}
      78%{{transform:translateX({W+160}px);opacity:1;}}
      80%,100%{{transform:translateX({W+160}px);opacity:0;}}
    }}
    .heat-sweep{{animation:sweepPass {cycle}s ease-in-out infinite;}}
    @keyframes todayPulse{{0%,100%{{opacity:1;stroke-width:2}}50%{{opacity:0.35;stroke-width:1.2}}}}
    .today-pulse{{animation:todayPulse 1.6s ease-in-out infinite;}}
    @keyframes tipFade{{0%,56%{{opacity:0}}62%,80%{{opacity:1}}88%,100%{{opacity:0}}}}
    .peak-tip{{animation:tipFade {cycle}s ease infinite;}}
    {''.join(col_css)}
    """

    crane_tx_static = f'transform="translate({(crane_x_start+crane_x_end)/2:.1f},0)"' if STATIC else ""

    body = f"""
    <text x="40" y="44" font-family="FragmentMono" font-size="11.5" letter-spacing="1.5" fill="{BUTTER}">CONTRIBUTION TETRIS</text>
    <text x="40" y="72" font-family="Bricolage" font-weight="800" font-size="26" fill="{TEXT}">{esc(fmt_num(data['streaks']['total']))} contributions dropping in</text>
    <text x="{W-40}" y="52" text-anchor="end" font-family="FragmentMono" font-size="11" fill="{MUTED}">53 × 7 grid · 16s gantry cycle</text>

    <!-- Steel overhead gantry rail -->
    <rect x="{gx-22:.1f}" y="{rail_y-6:.1f}" width="{grid_w+44:.1f}" height="8" rx="4" fill="#2A2E35" stroke="#3A3F48" stroke-width="1"/>
    <rect x="{gx-24:.1f}" y="{rail_y-10:.1f}" width="10" height="16" rx="2" fill="{TANGERINE}"/>
    <rect x="{gx+grid_w+14:.1f}" y="{rail_y-10:.1f}" width="10" height="16" rx="2" fill="{TANGERINE}"/>

    <!-- Animated gantry trolley + cable + claw + held block -->
    <g class="crane" {crane_tx_static}>
      <rect x="-22" y="{rail_y-12:.1f}" width="44" height="20" rx="5" fill="{BUTTER}" stroke="#141518" stroke-width="1.5"/>
      <rect x="-14" y="{rail_y-8:.1f}" width="8" height="4" rx="1" fill="#141518" opacity="0.5"/>
      <rect x="6" y="{rail_y-8:.1f}" width="8" height="4" rx="1" fill="#141518" opacity="0.5"/>
      <g class="crane-cable">
        <line x1="0" y1="{rail_y+8:.1f}" x2="0" y2="{rail_y+30:.1f}" stroke="#C9C3B8" stroke-width="2"/>
        <path d="M -8 {rail_y+32:.1f} L -3 {rail_y+27:.1f} L 3 {rail_y+27:.1f} L 8 {rail_y+32:.1f}" fill="none" stroke="{BUTTER}" stroke-width="2" stroke-linecap="round"/>
        <rect x="-6.5" y="{rail_y+32:.1f}" width="13" height="13" rx="2.5" fill="{TANGERINE}"/>
      </g>
    </g>

    <!-- Month & weekday labels -->
    {''.join(month_labels)}
    {weekday_labels}

    <!-- Grid cells -->
    <g>{''.join(active_cells)}</g>

    <!-- Light sweep masked to active contribution cells -->
    <g mask="url(#heatMask)" class="rm-hide">
      <rect class="heat-sweep" x="0" y="{gy-6:.1f}" width="130" height="{7*step+12:.1f}" fill="url(#tetrisSweep)" transform="skewX(-18)"/>
    </g>

    <!-- Today pulsing indicator -->
    {today_ring}

    <!-- Busiest day tooltip -->
    <g class="peak-tip rm-show">
      <line x1="{busy_xy[0]+cell/2:.1f}" y1="{busy_xy[1]:.1f}" x2="{busy_xy[0]+cell/2:.1f}" y2="{bt_y+22:.1f}" stroke="{TANGERINE}" stroke-width="1.2"/>
      <rect x="{bt_x:.1f}" y="{bt_y:.1f}" width="{bt_w:.1f}" height="22" rx="6" fill="{BG_ELEV}" stroke="{TANGERINE}" stroke-width="1.2"/>
      <text x="{bt_x + bt_w/2:.1f}" y="{bt_y+14.5:.1f}" text-anchor="middle" font-family="FragmentMono" font-size="10.5" fill="{TEXT}">{esc(bt_txt)}</text>
    </g>

    <!-- Legend -->
    <text x="{gx:.1f}" y="{leg_y+1:.1f}" font-family="FragmentMono" font-size="10.5" fill="{MUTED}">Busiest day: {esc(busiest['count'])} contributions · {esc(busiest['date'])}</text>
    <text x="{leg_x+30}" y="{leg_y+1:.1f}" text-anchor="end" font-family="FragmentMono" font-size="10.5" fill="{MUTED}">Less</text>
    {''.join(leg_sq)}
    <text x="{leg_x + 38 + 6*17 + 4}" y="{leg_y+1:.1f}" font-family="FragmentMono" font-size="10.5" fill="{MUTED}">More</text>
    """
    return build_svg(
        W, H, defs, style, body,
        font_specs=[("Bricolage", 700), ("Bricolage", 800), ("FragmentMono", 400)],
    )


# ---------------------------------------------------------------------------
# Card 08: Contribution Activity — Last 60 days 3D Extruded Ribbon (1280 x 356)
# ---------------------------------------------------------------------------
def render_activity(data: dict[str, Any]) -> str:
    W, H = 1280, 356
    days = sorted(data["days"], key=lambda d: d["date"])[-60:]
    n = len(days)
    max_c = max((d["count"] for d in days), default=1) or 1
    total_60 = sum(d["count"] for d in days)
    avg_60 = total_60 / n if n else 0

    # Isometric ribbon coordinates
    left_x, right_x = 84.0, W - 84.0
    span_w = right_x - left_x
    base_y = 294.0
    max_h = 114.0
    dx, dy = 22.0, -20.0  # 3D back-depth extrusion vector

    front_pts = []
    back_pts = []
    for i, d in enumerate(days):
        t = i / max(1, n - 1)
        x = left_x + t * span_w
        h = (d["count"] / max_c) * max_h
        y = base_y - h
        front_pts.append((x, y, d["count"], d["date"]))
        back_pts.append((x + dx, y + dy))

    # Isometric floor grid lines
    floor_lines = []
    for g in range(5):
        fy = base_y + g * 8 - 18
        floor_lines.append(
            f'<line x1="{left_x-14:.1f}" y1="{fy:.1f}" x2="{right_x+dx+12:.1f}" y2="{fy:.1f}" stroke="{BORDER}" stroke-width="0.9" stroke-opacity="0.65"/>'
        )
    for g in range(13):
        fx = left_x + (g / 12.0) * span_w
        floor_lines.append(
            f'<line x1="{fx:.1f}" y1="{base_y+14:.1f}" x2="{fx+dx:.1f}" y2="{base_y+dy-6:.1f}" stroke="{BORDER}" stroke-width="0.9" stroke-opacity="0.55"/>'
        )

    # Blend butter -> tangerine by height ratio
    def height_color(c: int) -> str:
        t = c / max_c
        r1, g1, b1 = hex_to_rgb(BUTTER)
        r2, g2, b2 = hex_to_rgb(TANGERINE)
        return rgb_to_hex(int(r1 + (r2 - r1) * t), int(g1 + (g2 - g1) * t), int(b1 + (b2 - b1) * t))

    # Roof quads
    quads = []
    for i in range(n - 1):
        fx0, fy0, c0, _ = front_pts[i]
        fx1, fy1, c1, _ = front_pts[i + 1]
        bx0, by0 = back_pts[i]
        bx1, by1 = back_pts[i + 1]
        col = height_color(max(c0, c1))
        quads.append(
            f'<polygon points="{fx0:.1f},{fy0:.1f} {fx1:.1f},{fy1:.1f} {bx1:.1f},{by1:.1f} {bx0:.1f},{by0:.1f}" '
            f'fill="{col}" stroke="{col}" stroke-width="0.6" opacity="0.94"/>'
        )

    # Front extruded face polygon
    ridge_d = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y, _, _ in front_pts)
    area_d = ridge_d + f" L {right_x:.1f},{base_y:.1f} L {left_x:.1f},{base_y:.1f} Z"

    # Peak marker
    peak_i = max(range(n), key=lambda i: front_pts[i][2])
    px, py, pc, pd = front_pts[peak_i]
    peak_lbl = f"Peak: {pc} · {dt.date.fromisoformat(pd).strftime('%b %d')}"
    pl_w = FM.width(peak_lbl, "FragmentMono", 400, 11) + 18
    pl_x = max(44, min(W - 44 - pl_w, px + dx / 2 - pl_w / 2))
    pl_y = max(94, py + dy - 46)

    # X-axis start/mid/end labels
    d_start = dt.date.fromisoformat(days[0]["date"]).strftime("%b %d")
    d_mid = dt.date.fromisoformat(days[n // 2]["date"]).strftime("%b %d")
    d_end = dt.date.fromisoformat(days[-1]["date"]).strftime("%b %d")

    defs = f"""
    <linearGradient id="ribbonFront" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{TANGERINE}" stop-opacity="0.92"/>
      <stop offset="55%" stop-color="#B04D17" stop-opacity="0.68"/>
      <stop offset="100%" stop-color="#2E160A" stop-opacity="0.25"/>
    </linearGradient>
    <radialGradient id="riderGlow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="1"/>
      <stop offset="40%" stop-color="{BUTTER}" stop-opacity="0.8"/>
      <stop offset="100%" stop-color="{TANGERINE}" stop-opacity="0"/>
    </radialGradient>
    """
    style = f"""
    @keyframes ribRise{{
      0%{{transform:scaleY(0.06);opacity:0.2}}
      18%,86%{{transform:scaleY(1);opacity:1}}
      100%{{transform:scaleY(0.06);opacity:0.2}}
    }}
    .rib-rise{{transform-origin:{W/2:.1f}px {base_y:.1f}px;animation:ribRise 8s cubic-bezier(.22,.9,.28,1) infinite;}}
    """

    rider = ""
    if not STATIC:
        rider = (
            f'<g>'
            f'<animateMotion dur="7s" repeatCount="indefinite" path="{ridge_d}"/>'
            f'<circle r="13" fill="url(#riderGlow)"/>'
            f'<circle r="4.5" fill="#FFF8DC" stroke="{TANGERINE}" stroke-width="1.5"/>'
            f'</g>'
        )
    else:
        rider = f'<circle cx="{px:.1f}" cy="{py:.1f}" r="5.5" fill="#FFF8DC" stroke="{TANGERINE}" stroke-width="2"/>'

    body = f"""
    <text x="40" y="44" font-family="FragmentMono" font-size="11.5" letter-spacing="1.5" fill="{TANGERINE}">CONTRIBUTION ACTIVITY</text>
    <text x="40" y="74" font-family="Bricolage" font-weight="800" font-size="26" fill="{TEXT}">Last 60 Days · 3D Ribbon</text>

    <!-- Summary chips -->
    <rect x="{W-280}" y="38" width="114" height="32" rx="16" fill="{BG_ELEV}" stroke="{BORDER}" stroke-width="1"/>
    <text x="{W-223}" y="58.5" text-anchor="middle" font-family="FragmentMono" font-size="11" fill="{TEXT}">{total_60} total</text>
    <rect x="{W-154}" y="38" width="114" height="32" rx="16" fill="{BG_ELEV}" stroke="{BORDER}" stroke-width="1"/>
    <text x="{W-97}" y="58.5" text-anchor="middle" font-family="FragmentMono" font-size="11" fill="{BUTTER}">{avg_60:.1f} / day</text>

    <!-- Floor grid -->
    {''.join(floor_lines)}

    <!-- Extruded 3D ribbon -->
    <g class="rib-rise rm-show">
      <path d="{area_d}" fill="url(#ribbonFront)"/>
      {''.join(quads)}
      <path d="{ridge_d}" fill="none" stroke="#FFF4C8" stroke-width="2.2" stroke-linejoin="round"/>
      {rider}
    </g>

    <!-- Peak tag -->
    <line x1="{px:.1f}" y1="{py:.1f}" x2="{pl_x + pl_w/2:.1f}" y2="{pl_y+24:.1f}" stroke="{BUTTER}" stroke-width="1.2" stroke-dasharray="3 3"/>
    <rect x="{pl_x:.1f}" y="{pl_y:.1f}" width="{pl_w:.1f}" height="24" rx="12" fill="{BG_ELEV}" stroke="{BUTTER}" stroke-width="1.2"/>
    <text x="{pl_x + pl_w/2:.1f}" y="{pl_y+15.5:.1f}" text-anchor="middle" font-family="FragmentMono" font-size="11" fill="{TEXT}">{esc(peak_lbl)}</text>

    <!-- Axis labels -->
    <text x="{left_x:.1f}" y="324" font-family="FragmentMono" font-size="11" fill="{MUTED}">{esc(d_start)}</text>
    <text x="{W/2:.1f}" y="324" text-anchor="middle" font-family="FragmentMono" font-size="11" fill="{MUTED}">{esc(d_mid)}</text>
    <text x="{right_x:.1f}" y="324" text-anchor="end" font-family="FragmentMono" font-size="11" fill="{MUTED}">{esc(d_end)}</text>
    """
    return build_svg(
        W, H, defs, style, body,
        font_specs=[("Bricolage", 700), ("Bricolage", 800), ("FragmentMono", 400)],
    )


# ---------------------------------------------------------------------------
# Card 09: Trophy Cabinet — 7 Auto-ranked 3D Metal Trophies (1280 x 316)
# ---------------------------------------------------------------------------
def render_trophies(data: dict[str, Any]) -> str:
    W, H = 1280, 316
    specs = [
        ("Commits", data["commits"], (250, 750, 1500), "fmt"),
        ("Stars", data["stars"], (5, 20, 50), "fmt"),
        ("PRs", data["prs"], (2, 10, 30), "fmt"),
        ("Repos", data["repos"], (5, 12, 25), "fmt"),
        ("Followers", data["followers"], (3, 15, 50), "fmt"),
        ("Issues", data["issues"], (1, 8, 25), "fmt"),
        ("Years", data["years"], (1, 2, 3), "yr"),
    ]

    tier_pal = {
        "GOLD": ("#FFF3B0", "#FFD45C", "#B87514", "#6B4108", BUTTER, "G"),
        "SILVER": ("#F5F7FA", "#C8CDD4", "#7C828C", "#42464D", "#E2E6EC", "S"),
        "BRONZE": ("#F2C8A0", "#CC8348", "#8A4A1C", "#4A250C", TANGERINE, "B"),
    }

    defs = [
        f"""
        <linearGradient id="spotBeam" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stop-color="#FFF2D6" stop-opacity="0.16"/>
          <stop offset="100%" stop-color="#FFF2D6" stop-opacity="0"/>
        </linearGradient>
        """
    ]
    for tname, (c0, c1, c2, c3, _, _) in tier_pal.items():
        # Wide gradient that slides horizontally like a cylindrical turntable!
        anim = "" if STATIC else (
            f'<animate attributeName="x1" values="-100%;0%" dur="4.2s" repeatCount="indefinite"/>'
            f'<animate attributeName="x2" values="100%;200%" dur="4.2s" repeatCount="indefinite"/>'
        )
        defs.append(
            f'<linearGradient id="metal_{tname}" x1="0%" y1="0%" x2="100%" y2="0%" spreadMethod="reflect">'
            f'<stop offset="0%" stop-color="{c2}"/>'
            f'<stop offset="28%" stop-color="{c1}"/>'
            f'<stop offset="48%" stop-color="{c0}"/>'
            f'<stop offset="68%" stop-color="{c1}"/>'
            f'<stop offset="100%" stop-color="{c3}"/>'
            f'{anim}</linearGradient>'
        )

    trophy_els = []
    style_parts = []
    pitch = 172.0
    x0 = 124.0

    for i, (label, val, (t_br, t_si, t_go), kind) in enumerate(specs):
        cx = x0 + i * pitch
        if val >= t_go:
            tier = "GOLD"
            next_t = t_go
            prog = 1.0
        elif val >= t_si:
            tier = "SILVER"
            next_t = t_go
            prog = (val - t_si) / (t_go - t_si)
        elif val >= t_br:
            tier = "BRONZE"
            next_t = t_si
            prog = (val - t_br) / (t_si - t_br)
        else:
            tier = "BRONZE"
            next_t = t_br
            prog = max(0.06, val / t_br) if t_br > 0 else 0.06

        _, _, _, _, acc, engrave = tier_pal[tier]
        val_str = f"{val:.1f}y" if kind == "yr" else fmt_num(int(val))

        style_parts.append(
            f'.tf{i}{{animation:tfloat 3.6s ease-in-out infinite {i*0.35:.2f}s;}}'
        )

        # Trophy chalice + handles + stem + pedestal + progress bar
        trophy_els.append(f"""
        <!-- Spotlight -->
        <polygon points="{cx-16},84 {cx+16},84 {cx+62},232 {cx-62},232" fill="url(#spotBeam)"/>

        <!-- 3D Pedestal -->
        <polygon points="{cx-48},224 {cx+48},224 {cx+38},210 {cx-38},210" fill="#23262C"/>
        <rect x="{cx-48}" y="224" width="96" height="16" rx="2" fill="#17191D" stroke="{BORDER}" stroke-width="1"/>
        <ellipse cx="{cx}" cy="217" rx="26" ry="5" fill="#000000" opacity="0.48"/>

        <!-- Floating 3D Trophy -->
        <g class="tf{i}">
          <!-- Handles -->
          <path d="M {cx-24},132 C {cx-42},132 {cx-40},158 {cx-18},160" fill="none" stroke="url(#metal_{tier})" stroke-width="5" stroke-linecap="round"/>
          <path d="M {cx+24},132 C {cx+42},132 {cx+40},158 {cx+18},160" fill="none" stroke="url(#metal_{tier})" stroke-width="5" stroke-linecap="round"/>
          <!-- Cup -->
          <path d="M {cx-26},122 L {cx+26},122 L {cx+20},162 C {cx+18},176 {cx-18},176 {cx-20},162 Z" fill="url(#metal_{tier})"/>
          <ellipse cx="{cx}" cy="122" rx="26" ry="5.5" fill="#1A1510" stroke="url(#metal_{tier})" stroke-width="2.2"/>
          <!-- Stem & base -->
          <rect x="{cx-5}" y="172" width="10" height="22" fill="url(#metal_{tier})"/>
          <path d="M {cx-20},194 L {cx+20},194 L {cx+24},204 L {cx-24},204 Z" fill="url(#metal_{tier})"/>
          <!-- Engraved rank letter -->
          <text x="{cx}" y="156" text-anchor="middle" font-family="Bricolage" font-weight="800" font-size="20" fill="#1A1208" opacity="0.72">{engrave}</text>
        </g>

        <!-- Label, value, tier & progress bar -->
        <text x="{cx}" y="258" text-anchor="middle" font-family="Bricolage" font-weight="700" font-size="13.5" fill="{TEXT}">{esc(label)}</text>
        <text x="{cx}" y="276" text-anchor="middle" font-family="FragmentMono" font-size="11" fill="{acc}">{esc(val_str)} · {tier}</text>
        <rect x="{cx-44}" y="286" width="88" height="5" rx="2.5" fill="{BG_WELL}"/>
        <rect x="{cx-44}" y="286" width="{88*min(1.0,prog):.1f}" height="5" rx="2.5" fill="{acc}"/>
        """)

    style = (
        "@keyframes tfloat{0%,100%{transform:translateY(0)}50%{transform:translateY(-6px)}}"
        + "".join(style_parts)
    )
    body = f"""
    <text x="40" y="44" font-family="FragmentMono" font-size="11.5" letter-spacing="1.5" fill="{BUTTER}">TROPHY CABINET</text>
    <text x="40" y="74" font-family="Bricolage" font-weight="800" font-size="26" fill="{TEXT}">Auto-Ranked Milestones</text>
    <text x="{W-40}" y="52" text-anchor="end" font-family="FragmentMono" font-size="11" fill="{MUTED}">Gold · Silver · Bronze</text>
    <line x1="40" y1="90" x2="{W-40}" y2="90" stroke="{BORDER}" stroke-width="1"/>
    {''.join(trophy_els)}
    """
    return build_svg(
        W, H, "".join(defs), style, body,
        font_specs=[("Bricolage", 700), ("Bricolage", 800), ("FragmentMono", 400)],
    )


# ---------------------------------------------------------------------------
# Card 10: GitHub Achievements — Hexagon Badges (1280 x 268)
# ---------------------------------------------------------------------------
def hex_points(cx: float, cy: float, r: float) -> str:
    pts = []
    for k in range(6):
        a = math.radians(60 * k - 30)
        pts.append(f"{cx + r * math.cos(a):.1f},{cy + r * math.sin(a):.1f}")
    return " ".join(pts)


def achievement_glyph(name: str, cx: float, cy: float, col: str) -> str:
    ln = name.lower()
    if "shark" in ln or "pull" in ln:
        # Original pull-shark wave + fin glyph
        return (
            f'<path d="M {cx-14},{cy+7} C {cx-10},{cy-6} {cx-1},{cy-17} {cx+9},{cy-18} C {cx+5},{cy-7} {cx+7},{cy+1} {cx+14},{cy+7} Z" fill="{col}"/>'
            f'<path d="M {cx-19},{cy+10} Q {cx-10},{cy+4} {cx},{cy+10} T {cx+19},{cy+10}" fill="none" stroke="{col}" stroke-width="3" stroke-linecap="round"/>'
            f'<path d="M {cx-15},{cy+16} Q {cx-7},{cy+12} {cx},{cy+16} T {cx+15},{cy+16}" fill="none" stroke="{col}" stroke-width="2.2" stroke-linecap="round" opacity="0.65"/>'
        )
    if "yolo" in ln:
        # Original lightning rocket spark glyph
        return (
            f'<polygon points="{cx+3},{cy-18} {cx-13},{cy+2} {cx-1},{cy+2} {cx-4},{cy+18} {cx+13},{cy-2} {cx+1},{cy-2}" fill="{col}"/>'
        )
    if "quickdraw" in ln:
        # Original crosshair/clock glyph
        return (
            f'<circle cx="{cx}" cy="{cy}" r="13" fill="none" stroke="{col}" stroke-width="3"/>'
            f'<path d="M {cx},{cy-8} L {cx},{cy+1} L {cx+7},{cy+4}" fill="none" stroke="{col}" stroke-width="2.8" stroke-linecap="round"/>'
        )
    if "pair" in ln:
        return (
            f'<circle cx="{cx-9}" cy="{cy-4}" r="7" fill="none" stroke="{col}" stroke-width="2.8"/>'
            f'<circle cx="{cx+9}" cy="{cy+4}" r="7" fill="none" stroke="{col}" stroke-width="2.8"/>'
        )
    # Default starburst
    return (
        f'<path d="M {cx},{cy-17} L {cx+5},{cy-5} L {cx+17},{cy} L {cx+5},{cy+5} '
        f'L {cx},{cy+17} L {cx-5},{cy+5} L {cx-17},{cy} L {cx-5},{cy-5} Z" fill="{col}"/>'
    )


def render_achievements(data: dict[str, Any]) -> str:
    W, H = 1280, 268
    earned = list(data["achievements"])
    earned_names = {a["name"].lower() for a in earned}
    targets = [
        {"name": "Quickdraw", "tier": "", "earned": "0"},
        {"name": "Pair Extraordinaire", "tier": "", "earned": "0"},
        {"name": "Starstruck", "tier": "", "earned": "0"},
    ]
    badges = list(earned)
    for t in targets:
        if len(badges) >= 5:
            break
        if t["name"].lower() not in earned_names:
            badges.append(t)

    colors = [TANGERINE, BUTTER, SAGE, BLUSH, "#D9BFA0"]
    n = len(badges)
    spacing = 212.0
    start_x = W / 2 - ((n - 1) * spacing) / 2
    cy = 152

    style_parts = []
    badge_els = []
    for i, b in enumerate(badges):
        cx = start_x + i * spacing
        is_earned = b.get("earned") == "1"
        col = colors[i % len(colors)] if is_earned else "#3B3F47"
        tier = b.get("tier", "")
        disp_name = FM.truncate(b["name"], "Bricolage", 700, 14, 175)

        if is_earned:
            style_parts.append(
                f'@keyframes hexFlip{i}{{0%,68%{{transform:scaleX(1)}}75%{{transform:scaleX(0.1)}}83%,100%{{transform:scaleX(1)}}}}'
                f'.hx{i}{{transform-origin:{cx:.1f}px {cy}px;animation:hexFlip{i} 7s ease-in-out infinite {i*0.9:.2f}s;}}'
            )
            bg_fill = BG_ELEV
            rim_dash = ""
            label_col = TEXT
            sub_txt = "EARNED"
            sub_col = col
        else:
            bg_fill = "#121317"
            rim_dash = 'stroke-dasharray="5 4"'
            label_col = MUTED
            sub_txt = "TARGET"
            sub_col = "#686C75"

        tier_chip = ""
        if tier:
            tw = FM.width(tier, "FragmentMono", 400, 11) + 14
            tier_chip = (
                f'<rect x="{cx+26:.1f}" y="{cy+22}" width="{tw:.1f}" height="21" rx="10.5" fill="{col}" stroke="{BG}" stroke-width="2"/>'
                f'<text x="{cx+26+tw/2:.1f}" y="{cy+36:.1f}" text-anchor="middle" font-family="FragmentMono" font-size="11" fill="{BG}">{esc(tier)}</text>'
            )

        badge_els.append(f"""
        <g class="{'hx'+str(i) if is_earned else ''}">
          <polygon points="{hex_points(cx, cy, 52)}" fill="{bg_fill}" stroke="{col}" stroke-width="2.6" {rim_dash}/>
          <polygon points="{hex_points(cx, cy, 43)}" fill="none" stroke="{col}" stroke-opacity="{'0.38' if is_earned else '0.18'}" stroke-width="1.2"/>
          {achievement_glyph(b['name'], cx, cy, col if is_earned else '#565A63')}
          {tier_chip}
        </g>
        <text x="{cx:.1f}" y="{cy+76}" text-anchor="middle" font-family="Bricolage" font-weight="700" font-size="14" fill="{label_col}">{esc(disp_name)}</text>
        <text x="{cx:.1f}" y="{cy+94}" text-anchor="middle" font-family="FragmentMono" font-size="10" letter-spacing="1.1" fill="{sub_col}">{sub_txt}</text>
        """)

    body = f"""
    <text x="40" y="44" font-family="FragmentMono" font-size="11.5" letter-spacing="1.5" fill="{BLUSH}">GITHUB ACHIEVEMENTS</text>
    <text x="40" y="74" font-family="Bricolage" font-weight="800" font-size="26" fill="{TEXT}">Earned Badges &amp; Next Targets</text>
    <text x="{W-40}" y="52" text-anchor="end" font-family="FragmentMono" font-size="10.5" fill="{MUTED}">github.com/{esc(PROFILE['username'])}?tab=achievements</text>
    <line x1="40" y1="90" x2="{W-40}" y2="90" stroke="{BORDER}" stroke-width="1"/>
    {''.join(badge_els)}
    """
    return build_svg(
        W, H, "", "".join(style_parts), body,
        font_specs=[("Bricolage", 700), ("Bricolage", 800), ("FragmentMono", 400)],
    )


# ---------------------------------------------------------------------------
# Card 11: Competitive Programming — 4 Solid-Colour Cards (1280 x 226)
# ---------------------------------------------------------------------------
def _cp_watermark(pid: str, x: float, y: float, cw: float, ch: float) -> str:
    if pid == "leetcode":
        return icon_svg("leetcode", x + cw - 114, y + ch - 112, 128, fill="#0F1012", opacity=0.12)
    wx, wy = x + cw - 108, y + ch - 110
    if pid == "streak":
        return (
            f'<g transform="translate({wx:.1f},{wy:.1f}) scale(4.8)" opacity="0.13">'
            f'<path d="M12 2c2 5 7 7 7 13a7 7 0 1 1-14 0c0-3 1.5-5.5 3.5-7 0 2.5 1.8 3.8 2.2 3.8C10.7 8 11 4.8 12 2z" fill="#0F1012"/>'
            f'</g>'
        )
    if pid == "beats":
        return (
            f'<g transform="translate({wx:.1f},{wy+6:.1f}) scale(4.4)" opacity="0.12">'
            f'<rect x="2" y="13" width="4" height="9" rx="1" fill="#0F1012"/>'
            f'<rect x="9" y="8" width="4" height="14" rx="1" fill="#0F1012"/>'
            f'<rect x="16" y="3" width="4" height="19" rx="1" fill="#0F1012"/>'
            f'</g>'
        )
    # badges hexagon star watermark
    return (
        f'<g transform="translate({wx+4:.1f},{wy+2:.1f}) scale(4.6)" opacity="0.12">'
        f'<polygon points="12,1 22,6.5 22,17.5 12,23 2,17.5 2,6.5" fill="#0F1012"/>'
        f'<path d="M12 6l1.7 3.8 4.1.4-3.1 2.7.9 4-3.6-2.1-3.6 2.1.9-4-3.1-2.7 4.1-.4z" fill="{BUTTER}"/>'
        f'</g>'
    )


def render_cp(data: dict[str, Any]) -> str:
    W, H = 1280, 226
    cp_list = data["cp"]
    cw = 294.0
    gap = 20.0
    sx0 = 22.0
    sy = 46.0
    ch = 166.0

    defs_parts = [
        """
        <linearGradient id="shineBand" x1="0%" y1="0%" x2="100%" y2="0%">
          <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
          <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.34"/>
          <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
        </linearGradient>
        """
    ]
    style_parts = [
        "@keyframes cpFloat{0%,100%{transform:translateY(0)}50%{transform:translateY(-5px)}}",
        "@keyframes shinePass{0%,62%{transform:translateX(-160px)}86%,100%{transform:translateX(380px)}}",
    ]
    cards = []

    for i, p in enumerate(cp_list):
        x = sx0 + i * (cw + gap)
        col = p["color"]
        cid = f"cpClip{i}"
        defs_parts.append(f'<clipPath id="{cid}"><rect x="{x:.1f}" y="{sy:.1f}" width="{cw:.1f}" height="{ch:.1f}" rx="16"/></clipPath>')
        style_parts.append(
            f'.cpf{i}{{animation:cpFloat 4.2s ease-in-out infinite {i*0.35:.2f}s;}}'
            f'.cps{i}{{animation:shinePass 5.8s ease-in-out infinite {i*0.5:.2f}s;}}'
        )
        badge_txt = p.get("badge", "LIVE")
        bw = FM.width(badge_txt, "FragmentMono", 400, 9.5, 0.8) + 14
        val_txt = str(p["value"])
        unit_txt = str(p["unit"])
        bar_w = (cw - 44) * max(0.08, min(1.0, p["progress"]))

        cards.append(f"""
        <a href="{esc(p['url'])}" target="_blank">
          <g class="cpf{i}">
            <rect x="{x:.1f}" y="{sy:.1f}" width="{cw:.1f}" height="{ch:.1f}" rx="16" fill="{col}"/>
            <g clip-path="url(#{cid})">
              {_cp_watermark(p['id'], x, sy, cw, ch)}
              <rect class="cps{i} rm-hide" x="{x-90:.1f}" y="{sy-20:.1f}" width="76" height="{ch+40:.1f}" fill="url(#shineBand)" transform="skewX(-18)"/>
            </g>

            <!-- Top label + status pill -->
            <text x="{x+22:.1f}" y="{sy+34:.1f}" font-family="Bricolage" font-weight="800" font-size="20" fill="#0F1012">{esc(p['name'])}</text>
            <rect x="{x+cw-20-bw:.1f}" y="{sy+18:.1f}" width="{bw:.1f}" height="20" rx="10" fill="#0F1012" fill-opacity="0.16"/>
            <text x="{x+cw-20-bw/2:.1f}" y="{sy+31.5:.1f}" text-anchor="middle" font-family="FragmentMono" font-size="9.5" letter-spacing="0.8" fill="#0F1012">{esc(badge_txt)}</text>

            <!-- Handle / subtitle -->
            <text x="{x+22:.1f}" y="{sy+54:.1f}" font-family="FragmentMono" font-size="11" fill="#0F1012" opacity="0.68">{esc(p['handle'])}</text>

            <!-- Big live value + unit -->
            <text x="{x+22:.1f}" y="{sy+110:.1f}" font-family="Bricolage" font-weight="800" font-size="44" fill="#0F1012">{esc(val_txt)}</text>
            <text x="{x+22 + FM.width(val_txt,'Bricolage',800,44) + 8:.1f}" y="{sy+107:.1f}" font-family="FragmentMono" font-size="11.5" fill="#0F1012" opacity="0.72">{esc(unit_txt)}</text>

            <!-- Subtext & progress bar -->
            <text x="{x+22:.1f}" y="{sy+132:.1f}" font-family="FragmentMono" font-size="10.5" fill="#0F1012" opacity="0.78">{esc(p['sub'])}</text>
            <rect x="{x+22:.1f}" y="{sy+144:.1f}" width="{cw-44:.1f}" height="6" rx="3" fill="#0F1012" fill-opacity="0.18"/>
            <rect x="{x+22:.1f}" y="{sy+144:.1f}" width="{bar_w:.1f}" height="6" rx="3" fill="#0F1012"/>
          </g>
        </a>
        """)

    body = f"""
    <text x="26" y="30" font-family="FragmentMono" font-size="11.5" letter-spacing="1.5" fill="{MUTED}">PROBLEM SOLVING <tspan fill="{TANGERINE}">· live from leetcode.com/u/{esc(PROFILE['leetcode_user'])}</tspan></text>
    {''.join(cards)}
    """
    return build_svg(
        W, H, "".join(defs_parts), "".join(style_parts), body,
        font_specs=[("Bricolage", 700), ("Bricolage", 800), ("FragmentMono", 400)],
        draw_frame=False,
    )


# ---------------------------------------------------------------------------
# Card 12: Featured Projects — 4 Solid-Colour Pinned Repo Cards (1280 x 268)
# ---------------------------------------------------------------------------
def render_projects(data: dict[str, Any]) -> str:
    W, H = 1280, 268
    projects = PROFILE["projects"]
    cw = 294.0
    gap = 20.0
    sx0 = 22.0
    sy = 46.0
    ch = 206.0

    cards = []
    defs = """
    <linearGradient id="projShine" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    """
    for i, proj in enumerate(projects):
        x = sx0 + i * (cw + gap)
        col = proj["color"]
        stars = data["repo_stars"].get(proj["name"], proj["stars_fallback"])
        desc_lines = FM.wrap(proj["desc"], "Bricolage", 500, 13.0, cw - 40, max_lines=2)
        desc_svg = "".join(
            f'<text x="{x+20:.1f}" y="{sy+74+li*19:.1f}" font-family="Bricolage" font-weight="500" font-size="13" fill="#0F1012" opacity="0.86">{esc(l)}</text>'
            for li, l in enumerate(desc_lines)
        )

        # Tech logo chips
        chip_x = x + 20
        chip_y = sy + 158
        chips = []
        for slug, tname in proj["tech"]:
            tw = FM.width(tname, "FragmentMono", 400, 10.0)
            chw = tw + 26
            if chip_x + chw > x + cw - 12:
                break
            chips.append(
                f'<rect x="{chip_x:.1f}" y="{chip_y:.1f}" width="{chw:.1f}" height="24" rx="12" fill="#0F1012" fill-opacity="0.14"/>'
                f'{icon_svg(slug, chip_x+7, chip_y+5.5, 13, fill="#0F1012")}'
                f'<text x="{chip_x+23:.1f}" y="{chip_y+15.5:.1f}" font-family="FragmentMono" font-size="10" fill="#0F1012">{esc(tname)}</text>'
            )
            chip_x += chw + 6

        # Language pill + star count
        lang_w = FM.width(proj["lang"], "FragmentMono", 400, 10.5) + 26
        star_svg = ""
        if stars > 0:
            star_svg = (
                f'<g transform="translate({x+cw-52:.1f},{sy+122:.1f})">'
                f'<path d="M7 1l1.8 3.6L13 5.2l-3 2.9.7 4.1L7 10.2 3.3 12.2 4 8.1 1 5.2l4.2-.6L7 1z" fill="#0F1012"/>'
                f'</g>'
                f'<text x="{x+cw-32:.1f}" y="{sy+132.5:.1f}" font-family="FragmentMono" font-size="11.5" fill="#0F1012">{stars}</text>'
            )

        cards.append(f"""
        <a href="{esc(proj['url'])}" target="_blank">
          <g>
            <rect x="{x:.1f}" y="{sy:.1f}" width="{cw:.1f}" height="{ch:.1f}" rx="16" fill="{col}"/>
            <!-- Repo icon + name + Public chip -->
            <path d="M{x+21:.1f} {sy+25:.1f}h9a2 2 0 0 1 2 2v12h-11v-14zm2 2v10h7v-10h-7z" fill="#0F1012" opacity="0.82"/>
            <text x="{x+38:.1f}" y="{sy+37:.1f}" font-family="Bricolage" font-weight="800" font-size="17" fill="#0F1012">{esc(FM.truncate(proj['name'],'Bricolage',800,17,156))}</text>
            <rect x="{x+cw-66:.1f}" y="{sy+21:.1f}" width="46" height="20" rx="10" fill="none" stroke="#0F1012" stroke-opacity="0.45" stroke-width="1.2"/>
            <text x="{x+cw-43:.1f}" y="{sy+34.5:.1f}" text-anchor="middle" font-family="FragmentMono" font-size="9.5" fill="#0F1012">Public</text>

            <!-- Description -->
            {desc_svg}

            <!-- Language pill & stars -->
            <rect x="{x+20:.1f}" y="{sy+118:.1f}" width="{lang_w:.1f}" height="22" rx="11" fill="#0F1012"/>
            <circle cx="{x+31:.1f}" cy="{sy+129:.1f}" r="3.5" fill="{col}"/>
            <text x="{x+39:.1f}" y="{sy+132.5:.1f}" font-family="FragmentMono" font-size="10.5" fill="{TEXT}">{esc(proj['lang'])}</text>
            {star_svg}

            <!-- Tech logo chips -->
            {''.join(chips)}
          </g>
        </a>
        """)

    body = f"""
    <text x="26" y="30" font-family="FragmentMono" font-size="11.5" letter-spacing="1.5" fill="{MUTED}">FEATURED PROJECTS <tspan fill="{SAGE}">· pinned from github.com/{esc(PROFILE['username'])}</tspan></text>
    {''.join(cards)}
    """
    return build_svg(
        W, H, defs, "", body,
        font_specs=[("Bricolage", 500), ("Bricolage", 800), ("FragmentMono", 400)],
        draw_frame=False,
    )


# ---------------------------------------------------------------------------
# Card 13: 7 Link Buttons (each 170 x 64, rendered at 13.4% in README)
# ---------------------------------------------------------------------------
def render_button(idx: int, btn: dict[str, str]) -> str:
    W, H = 170, 64
    acc = btn["accent"]
    defs = f"""
    <linearGradient id="btnGlow{idx}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{acc}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{acc}" stop-opacity="1"/>
      <stop offset="100%" stop-color="{acc}" stop-opacity="0"/>
    </linearGradient>
    """
    style = f"""
    @keyframes underGlow{idx}{{
      0%,100%{{opacity:0.55;transform:scaleX(0.76)}}
      50%{{opacity:1;transform:scaleX(1)}}
    }}
    .ug{idx}{{transform-origin:{W/2}px {H-8}px;animation:underGlow{idx} 3.2s ease-in-out infinite {idx*0.28:.2f}s;}}
    """
    lbl = btn["label"]
    lw = FM.width(lbl, "Bricolage", 700, 14.5)
    icon_sz = 20
    gap = 9
    total_w = icon_sz + gap + lw
    sx = (W - total_w) / 2
    body = f"""
    <rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="14" fill="{BG}" stroke="{BORDER}" stroke-width="1.5"/>
    {icon_svg(btn['icon'], sx, 20, icon_sz, fill=acc)}
    <text x="{sx + icon_sz + gap:.1f}" y="35.5" font-family="Bricolage" font-weight="700" font-size="14.5" fill="{TEXT}">{esc(lbl)}</text>
    <rect class="ug{idx}" x="22" y="{H-9}" width="{W-44}" height="3" rx="1.5" fill="url(#btnGlow{idx})"/>
    """
    return build_svg(
        W, H, defs, style, body,
        font_specs=[("Bricolage", 700)],
        draw_frame=False,
    )


# ---------------------------------------------------------------------------
# Card 14: Footer Typewriter (1280 x 96)
# ---------------------------------------------------------------------------
def render_footer() -> str:
    W, H = 1280, 96
    msg = "Thanks for stopping by — let's build something that scales."
    fsz = 21.0
    mw = FM.width(msg, "FragmentMono", 400, fsz)
    mx = (W - mw) / 2
    my = 55

    defs = f'<clipPath id="footClip"><rect class="foot-clip rm-show" x="{mx:.1f}" y="26" width="{mw+8 if STATIC else 0:.1f}" height="44"/></clipPath>'
    style = f"""
    @keyframes footType{{
      0%{{width:0}}
      48%,84%{{width:{mw+6:.1f}px}}
      96%,100%{{width:0}}
    }}
    @keyframes footCur{{
      0%{{transform:translateX(0)}}
      48%,84%{{transform:translateX({mw+6:.1f}px)}}
      96%,100%{{transform:translateX(0)}}
    }}
    @keyframes curBlink{{0%,49%{{opacity:1}}50%,100%{{opacity:0}}}}
    .foot-clip{{animation:footType 9s steps({len(msg)}, end) infinite;}}
    .foot-cur{{animation:footCur 9s steps({len(msg)}, end) infinite, curBlink 0.75s step-end infinite;}}
    """
    cur_x = mx + mw + 6 if STATIC else mx
    body = f"""
    <circle cx="42" cy="48" r="4" fill="{TANGERINE}"/>
    <circle cx="58" cy="48" r="4" fill="{BUTTER}"/>
    <circle cx="74" cy="48" r="4" fill="{SAGE}"/>
    <circle cx="{W-42}" cy="48" r="4" fill="{SAGE}"/>
    <circle cx="{W-58}" cy="48" r="4" fill="{BUTTER}"/>
    <circle cx="{W-74}" cy="48" r="4" fill="{TANGERINE}"/>

    <g clip-path="url(#footClip)">
      <text x="{mx:.1f}" y="{my}" font-family="FragmentMono" font-size="{fsz}" fill="{TEXT}">{esc(msg)}</text>
    </g>
    <rect class="foot-cur" x="{mx:.1f}" y="{my-19}" width="11" height="23" rx="2" fill="{TANGERINE}" {f'transform="translate({mw+6:.1f},0)"' if STATIC else ''}/>
    """
    return build_svg(
        W, H, defs, style, body,
        font_specs=[("FragmentMono", 400)],
        extra_chars=msg,
    )


# ---------------------------------------------------------------------------
# Write README.md
# ---------------------------------------------------------------------------
def write_readme() -> None:
    u = PROFILE["username"]
    btns_html = "\n".join(
        f'  <a href="{esc(b["url"])}"><img src="profile/cards/13-btn-{i+1}.svg" width="13.4%" alt="{esc(b["label"])}" /></a>'
        for i, b in enumerate(PROFILE["buttons"])
    )
    proj_links = " · ".join(
        f'[{p["name"]}]({p["url"]})' for p in PROFILE["projects"]
    )
    readme = f"""<div align="center">

<img src="profile/cards/01-header.svg" width="100%" alt="{PROFILE['name']} — Header" />

<br/>

<img src="https://komarev.com/ghpvc/?username={u}&color=FF8A3D&style=flat-square&label=PROFILE+VIEWS" alt="Profile views" />

<br/><br/>

<img src="profile/cards/02-about.svg" width="100%" alt="About {PROFILE['name']}" />

<br/><br/>

<img src="profile/cards/03-tech-stack.svg" width="100%" alt="Tech Stack — 36 Tools" />

<br/><br/>

<img src="profile/cards/04-stats.svg" width="49%" alt="GitHub Stats" />
<img src="profile/cards/05-languages.svg" width="49%" alt="Most Used Languages" />

<br/><br/>

<img src="profile/cards/06-streak.svg" width="100%" alt="Contribution Streak" />

<br/><br/>

<img src="profile/cards/07-tetris.svg" width="100%" alt="Contribution Tetris" />

<br/><br/>

<img src="profile/cards/08-activity.svg" width="100%" alt="Contribution Activity — Last 60 Days" />

<br/><br/>

<img src="profile/cards/09-trophies.svg" width="100%" alt="Trophy Cabinet" />

<br/><br/>

<img src="profile/cards/10-achievements.svg" width="100%" alt="GitHub Achievements" />

<br/><br/>

<img src="profile/cards/11-cp.svg" width="100%" alt="Problem Solving — Live from LeetCode" />

<br/><br/>

<img src="profile/cards/12-projects.svg" width="100%" alt="Featured Projects" />

<sub>{proj_links}</sub>

<br/><br/>

<p align="center">
{btns_html}
</p>

<br/>

<img src="profile/cards/14-footer.svg" width="100%" alt="Thanks for stopping by" />

</div>
"""
    (ROOT.parent / "README.md").write_text(readme, encoding="utf-8")


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------
def main() -> None:
    print(f"Rendering profile cards for @{PROFILE['username']} (STATIC={int(STATIC)}, TOKEN={'yes' if GITHUB_TOKEN else 'no'})...")
    data = gather_data()
    print(
        f"Data source: {data['source']} | followers={data['followers']} stars={data['stars']} "
        f"repos={data['repos']} commits={data['commits']} yearly={data['yearly_contributions']} "
        f"streak={data['streaks']['current']}/{data['streaks']['longest']} "
        f"tiles={len(data['avatar_tiles'])} achievements={len(data['achievements'])}"
    )

    outputs: dict[str, str] = {
        "01-header.svg": render_header(data),
        "02-about.svg": render_about(data),
        "03-tech-stack.svg": render_tech_stack(),
        "04-stats.svg": render_stats(data),
        "05-languages.svg": render_languages(data),
        "06-streak.svg": render_streak(data),
        "07-tetris.svg": render_tetris(data),
        "08-activity.svg": render_activity(data),
        "09-trophies.svg": render_trophies(data),
        "10-achievements.svg": render_achievements(data),
        "11-cp.svg": render_cp(data),
        "12-projects.svg": render_projects(data),
        "14-footer.svg": render_footer(),
    }
    for i, btn in enumerate(PROFILE["buttons"]):
        outputs[f"13-btn-{i+1}.svg"] = render_button(i, btn)

    for fname, content in sorted(outputs.items()):
        p = CARDS_DIR / fname
        p.write_text(content, encoding="utf-8")
        print(f"  wrote {fname:22s} ({len(content.encode('utf-8'))/1024:6.1f} KB)")

    write_readme()
    print("  wrote README.md")
    print("Done! All cards validated as well-formed XML.")


if __name__ == "__main__":
    main()
