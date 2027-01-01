"""BrowserMCP command generators for FB Marketplace, OLX, and WhatsApp Web sharing."""
from __future__ import annotations

import urllib.parse
from pathlib import Path
from typing import Any

CITY_PRESETS: dict[str, dict[str, Any]] = {
    "mumbai": {
        "fb_slug": "mumbai",
        "olx_slug": "mumbai_g4058997",
        "keywords": [
            "mumbai", "navi mumbai", "thane", "bandra", "andheri", "powai", "goregaon",
            "juhu", "worli", "dadar", "mulund", "borivali", "malad", "kandivali", "vashi",
            "nerul", "airoli", "dombivli", "mira road", "chembur", "santacruz", "kanjurmarg",
            "naigaon", "diva", "aarey", "wadala", "kurla",
        ],
    },
    "mumbai+pune": {
        "fb_slug": "mumbai",
        "olx_slug": "mumbai_g4058997",
        "keywords": [
            "mumbai", "navi mumbai", "thane", "bandra", "andheri", "powai", "goregaon",
            "kandivali", "vashi", "chembur", "santacruz", "kanjurmarg", "naigaon", "diva",
            "aarey", "pune", "pimpri", "chinchwad",
        ],
    },
    "bengaluru": {
        "fb_slug": "bangalore",
        "olx_slug": "bengaluru_g4058803",
        "keywords": ["bengaluru", "bangalore", "whitefield", "koramangala", "indiranagar", "hsr"],
    },
    "delhi": {
        "fb_slug": "delhi",
        "olx_slug": "delhi_g4058659",
        "keywords": ["delhi", "new delhi", "gurugram", "gurgaon", "noida", "faridabad", "ghaziabad"],
    },
    "pune": {
        "fb_slug": "pune",
        "olx_slug": "pune_g4059014",
        "keywords": ["pune", "pimpri", "chinchwad", "hinjewadi", "baner", "kothrud", "wakad"],
    },
    "hyderabad": {
        "fb_slug": "hyderabad",
        "olx_slug": "hyderabad_g4058526",
        "keywords": ["hyderabad", "secunderabad", "gachibowli", "madhapur", "kondapur"],
    },
}

DEFAULT_FB_CUDA_QUERIES = [
    "rtx 3090",
    "rtx 4090",
    "rtx 5090",
    "rtx 4080",
    "rtx 5080",
    "rtx 5070 ti",
    "rtx 5060 ti 16gb",
    "rtx 4070 ti super",
    "rtx 4060 ti 16gb",
    "rtx a4000",
    "rtx a5000",
    "rtx a6000",
    "quadro rtx",
    "tesla p40",
    "tesla v100",
    "nvidia a100",
]

DEFAULT_OLX_CUDA_QUERIES = [
    "rtx-3090",
    "rtx-4090",
    "rtx-5090",
    "rtx-4080",
    "rtx-5080",
    "rtx-5070-ti",
    "rtx-5060-ti",
    "rtx-4070-ti-super",
    "rtx-4060-ti",
    "rtx-a4000",
    "rtx-a5000",
    "rtx-a6000",
    "quadro-rtx",
    "nvidia-tesla",
    "nvidia-a100",
]


def _escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def generate_search_commands(
    *,
    city: str = "mumbai",
    fb_slug: str | None = None,
    olx_slug: str | None = None,
    fb_tab_id: str | None = None,
    olx_tab_id: str | None = None,
) -> dict[str, str]:
    preset = CITY_PRESETS.get(city.lower(), {})
    fb_city = fb_slug or preset.get("fb_slug") or city.lower()
    olx_city = olx_slug or preset.get("olx_slug") or city.lower()

    fb_lines = [f"tab select {fb_tab_id}"] if fb_tab_id else ["# tab select <FB_TAB_ID>"]
    for q in DEFAULT_FB_CUDA_QUERIES:
        url = f"https://www.facebook.com/marketplace/{fb_city}/search/?query={urllib.parse.quote(q)}"
        js = (
            f"() => ({{ q: 'fb {q}', items: [...document.querySelectorAll('a[href*=\"/marketplace/item/\"]')]"
            ".map(a => ({ href: a.href.split('?')[0], lines: a.innerText.trim().split(/\\n+/) })) })"
        )
        fb_lines.extend([f"goto {url}", "wait 2200", f'eval --max all "{_escape(js)}"'])

    olx_lines = [f"tab select {olx_tab_id}"] if olx_tab_id else ["# tab select <OLX_TAB_ID>"]
    for q in DEFAULT_OLX_CUDA_QUERIES:
        url = f"https://www.olx.in/{olx_city}/q-{urllib.parse.quote(q)}"
        js = (
            f"() => ({{ q: 'olx {q}', url: location.href, items: [...document.querySelectorAll('li[data-aut-id=\"itemBox3\"], li[data-aut-id=\"itemBox\"], a[href*=\"/item/\"]')]"
            ".map(el => { const a = el.tagName === 'A' ? el : el.querySelector('a[href*=\"/item/\"]'); "
            "return a ? { href: a.href.split('?')[0], lines: (el.innerText || a.innerText).trim().split(/\\n+/) } : null; }).filter(Boolean) })"
        )
        olx_lines.extend([f"goto {url}", "wait 2600", f'eval --max all "{_escape(js)}"'])

    return {
        "fb_search.txt": "\n".join(fb_lines) + "\n",
        "olx_search.txt": "\n".join(olx_lines) + "\n",
    }


def generate_inspect_commands(
    candidates: list[dict[str, Any]],
    *,
    limit: int = 18,
    fb_tab_id: str | None = None,
    olx_tab_id: str | None = None,
) -> dict[str, str]:
    chosen = candidates[:limit]
    fb_items = [c for c in chosen if c.get("source") == "FB"]
    olx_items = [c for c in chosen if c.get("source") == "OLX"]

    out: dict[str, str] = {}
    if fb_items:
        lines = [f"tab select {fb_tab_id}"] if fb_tab_id else ["# tab select <FB_TAB_ID>"]
        see_more = (
            "() => { [...document.querySelectorAll('div[role=\"button\"], span')]"
            ".filter(el => /^See more$/i.test((el.innerText||'').trim())).forEach(el => el.click()); return true; }"
        )
        read_fb = "() => ({ url: location.href, text: (document.querySelector('div[role=\"main\"]') || document.body).innerText.slice(0, 2200) })"
        for c in fb_items:
            lines.extend([f"goto {c['url']}", "wait 2200", f'eval "{_escape(see_more)}"', "wait 400", f'eval "{_escape(read_fb)}"'])
        out["fb_inspect.txt"] = "\n".join(lines) + "\n"

    if olx_items:
        lines = [f"tab select {olx_tab_id}"] if olx_tab_id else ["# tab select <OLX_TAB_ID>"]
        read_olx = "() => ({ url: location.href, text: document.body.innerText.slice(0, 2400) })"
        for c in olx_items:
            lines.extend([f"goto {c['url']}", "wait 2000", f'eval "{_escape(read_olx)}"'])
        out["olx_inspect.txt"] = "\n".join(lines) + "\n"

    return out


def generate_whatsapp_share_commands(file_path: Path, *, tab_id: str | None = None) -> str:
    abs_path = str(file_path.resolve())
    lines = [
        "# Open the target chat in WhatsApp Web first, then run:",
        f"tab select {tab_id}" if tab_id else "# tab select <WHATSAPP_TAB_ID>",
        "click getByRole('button', { name: 'Attach' })",
        "wait 600",
        f"upload getByRole('menuitem', {{ name: 'Document' }}) {abs_path}",
        "wait 1500",
        "snapshot -i --depth 4",
        "# Verify recipient & filename, then click Send:",
        "# click getByRole('button', { name: /Send 1 selected/i })",
    ]
    return "\n".join(lines) + "\n"
