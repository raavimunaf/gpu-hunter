"""Description inspection analyzer: dead-card, scam-ring, multi-unit & rig-caveat detection."""
from __future__ import annotations

import datetime as dt
import re
from typing import Any

from .catalog import NVIDIA_CUDA_CATALOG
from .parser import compute_value_metrics, detect_cuda_gpu

SPEC_BY_KEY = {s.key: s for s in NVIDIA_CUDA_CATALOG}

DEAD_OR_FAULTY_RE = re.compile(
    r"\b(?:non[- ]?function(?:al|ing)?|not\s+working|dead\s*(?:gpu|card)?|for\s+parts|parts\s+only|repair\s+only|no\s+display|vram\s+issue|artifact(?:s|ing)?|crashes\s+under\s+load|faulty|defective|code\s*43)\b",
    re.IGNORECASE,
)

EBAY_BOILERPLATE_RE = re.compile(
    r"(?:Computers/Tablets\s*&\s*Networking\s*>|Compatible\s+Part\s+Number\s+1|An item that has been previously used)",
    re.IGNORECASE,
)

MULTI_QTY_RE = re.compile(r"\b(\d+)\s*(?:nos|units?|pcs|pieces|cards)\s*(?:available|for\s+sale|in\s+stock)?\b", re.IGNORECASE)
WARRANTY_RE = re.compile(
    r"(\d+(?:\.\d+)?\s*(?:year|yr|month|mo|day)[s]?\s*(?:seller|store|testing|my[- ]side|official|company)?\s*warranty(?:\s*remaining)?|under\s+warr?ant(?:y|ee)|bill\s*(?:and|&|\+)\s*box|gst\s*(?:bill|invoice))",
    re.IGNORECASE,
)
NO_SSD_RE = re.compile(r"\b(?:ssd|nvme|storage)[^\n]{0,25}not\s+included|without\s+(?:ssd|storage|nvme)\b", re.IGNORECASE)


def _extract_seller_meta(text: str) -> dict[str, Any]:
    out: dict[str, Any] = {"seller": "", "seller_since": "", "seller_items_listed": None}
    m_olx = re.search(
        r"Posted By\s*\n?\s*([^\n]+)\s*\nMember since\s+([^\n]+)(?:\s*\n(\d+)\s*\nItems listed)?",
        text,
        re.IGNORECASE,
    )
    if m_olx:
        out["seller"] = m_olx.group(1).strip()
        out["seller_since"] = m_olx.group(2).strip()
        if m_olx.group(3):
            out["seller_items_listed"] = int(m_olx.group(3))
        return out

    m_fb = re.search(r"Seller details\s*\n([^\n]+)\n(?:[^\n]*\n){0,2}Joined Facebook in\s+(\d{4})", text, re.IGNORECASE)
    if m_fb:
        out["seller"] = m_fb.group(1).strip()
        out["seller_since"] = f"FB {m_fb.group(2)}"
    return out


def _extract_clean_description(source: str, full_text: str) -> str:
    if source == "OLX":
        m = re.search(r"Description\s*\n(.*?)(?:\n₹\s*[\d,]|\nPosted By|\nAD ID\b)", full_text, re.S)
        if m:
            return m.group(1).strip()[:1400]
    elif source == "FB":
        m = re.search(r"Details\s*\n(.*?)(?:\nLocation is approximate|\nSeller information)", full_text, re.S)
        if m:
            return m.group(1).strip()[:1400]
    return full_text[:1000].strip()


def _is_recent_account(seller_since: str, *, reference_year: int | None = None) -> bool:
    if not seller_since:
        return False
    low = seller_since.lower()
    if any(k in low for k in ("day ago", "days ago", "today", "yesterday", "week ago", "weeks ago")):
        return True
    ref_yr = reference_year or dt.date.today().year
    m = re.search(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\s+(\d{4})\b", low)
    if m:
        yr = int(m.group(2))
        if yr >= ref_yr:
            return True
        if yr == ref_yr - 1 and m.group(1) in ("oct", "nov", "dec"):
            return True
    return False


def analyze_gpu_listing(
    cand: dict[str, Any],
    desc_page_text: str | None = None,
    *,
    reference_year: int | None = None,
) -> dict[str, Any]:
    """Enrich a CUDA GPU candidate with description parsing and dead/scam risk verdicts."""
    item = dict(cand)
    risks: list[str] = []
    notes: list[str] = list(item.get("notes") or [])

    combined_title_desc = item.get("title", "")
    if desc_page_text:
        clean_desc = _extract_clean_description(item.get("source", ""), desc_page_text)
        item["description"] = clean_desc
        combined_title_desc = f"{item.get('title', '')}\n{clean_desc}"

        meta = _extract_seller_meta(desc_page_text)
        item.update({k: v for k, v in meta.items() if v is not None and v != ""})

        # Refine GPU SKU if description reveals exact model (e.g., server with RTX A4000 inside)
        det = detect_cuda_gpu(clean_desc, include_laptops=False)
        if det and not item.get("gpu_key"):
            spec, cnt = det
            item["gpu_key"] = spec.key
            item["gpu_name"] = f"{cnt}x {spec.name}" if cnt > 1 else spec.name
            item["vram_gb"] = spec.vram_gb * cnt
            item["bandwidth_gbs"] = spec.bandwidth_gbs
            item["price_per_gb"], item["gb_per_100k"] = compute_value_metrics(item["price"], item["vram_gb"], item.get("currency", "INR"))

        # Check warranty / stock notes
        wm = WARRANTY_RE.search(clean_desc)
        if wm:
            item["warranty"] = re.sub(r"\s+", " ", wm.group(1)).strip()

        qm = MULTI_QTY_RE.search(clean_desc)
        if qm:
            qty = int(qm.group(1))
            if 2 <= qty <= 20:
                notes.append(f"{qty} units available (multi-GPU option)")

        if NO_SSD_RE.search(clean_desc):
            notes.append("No SSD/NVMe included")

        # Hard check 1: Dead / non-functional / faulty VRAM card
        if DEAD_OR_FAULTY_RE.search(combined_title_desc):
            risks.append("Dead / non-functional / faulty card disclosed")
            item["risk_flags"] = risks
            item["notes"] = notes
            item["verdict"] = "DEAD_OR_FAULTY"
            return item

        # Hard check 2: eBay-scraped boilerplate
        if EBAY_BOILERPLATE_RE.search(clean_desc):
            risks.append("Copy-pasted eBay category/part-number boilerplate")

        # Hard check 3: Recent account with bulk ads (scam ring signature)
        listed_n = item.get("seller_items_listed")
        recent = _is_recent_account(str(item.get("seller_since") or ""), reference_year=reference_year)
        if recent and listed_n is not None and listed_n >= 40:
            risks.append(f"Recent account ({item.get('seller_since')}) with {listed_n} bulk listings")

        # Hard check 4: Impossible price anomaly vs realistic used-market floor
        spec = SPEC_BY_KEY.get(str(item.get("gpu_key") or ""))
        if spec and item.get("currency", "INR") == "INR":
            expected_floor = spec.inr_floor_total * max(1, int(item.get("gpu_count") or 1))
            if item["price"] < expected_floor * 0.65:
                risks.append(
                    f"Suspiciously cheap: ₹{item['price']:,} (<65% of realistic ₹{expected_floor:,} floor for {spec.name})"
                )

        # Short 1-line description caution on expensive cards
        if len(clean_desc.strip()) < 35 and item["price"] >= 50000 and not risks:
            risks.append("Minimal description — mandatory in-person FurMark/VRAM stress test, zero advance")

        scam_signals = sum(
            1 for r in risks if any(k in r for k in ("Suspiciously cheap", "Recent account", "boilerplate"))
        )
        if scam_signals >= 2 or (any("Suspiciously cheap" in r for r in risks) and (recent or (listed_n or 0) >= 40)):
            item["verdict"] = "LIKELY_SCAM"
        elif risks:
            item["verdict"] = "CAUTION"
        else:
            item["verdict"] = "VERIFIED"

        item["risk_flags"] = risks
        item["notes"] = notes
        return item

    # Card-only pre-check
    if DEAD_OR_FAULTY_RE.search(combined_title_desc):
        item["risk_flags"] = ["Dead / non-functional card in title"]
        item["verdict"] = "DEAD_OR_FAULTY"
        return item

    spec = SPEC_BY_KEY.get(str(item.get("gpu_key") or ""))
    if spec and item.get("currency", "INR") == "INR" and item["price"] < spec.inr_floor_total * 0.65:
        risks.append("Card price far below market floor — inspect description & seller!")
    item["risk_flags"] = risks
    item["notes"] = notes
    item["verdict"] = "UNVERIFIED"
    return item


def merge_and_analyze(
    candidates: list[dict[str, Any]],
    descriptions: list[dict[str, Any]] | None = None,
    *,
    reference_year: int | None = None,
) -> list[dict[str, Any]]:
    desc_by_url: dict[str, str] = {}
    for d in descriptions or []:
        u = str(d.get("url") or d.get("href") or "").split("?")[0].strip()
        txt = str(d.get("text") or d.get("description") or "")
        if u and txt:
            desc_by_url[u] = txt

    analyzed = [
        analyze_gpu_listing(c, desc_by_url.get(str(c.get("url") or "").split("?")[0].strip()), reference_year=reference_year)
        for c in candidates
    ]
    verdict_order = {"VERIFIED": 0, "CAUTION": 1, "UNVERIFIED": 2, "DEAD_OR_FAULTY": 3, "LIKELY_SCAM": 4}
    analyzed.sort(
        key=lambda x: (
            verdict_order.get(x.get("verdict", "UNVERIFIED"), 9),
            x.get("price_per_gb") or 10**9,
            -(x.get("vram_gb") or 0),
            x.get("price") or 10**9,
        )
    )
    return analyzed


def _fmt_price(price: int, currency: str) -> str:
    return f"${price:,}" if currency == "USD" else f"₹{price:,}"


def render_gpu_report_markdown(
    analyzed: list[dict[str, Any]],
    *,
    city: str = "Mumbai",
    top_n: int = 20,
) -> str:
    good_gpus = [x for x in analyzed if x.get("verdict") in ("VERIFIED", "CAUTION") and x.get("listing_type") == "GPU"]
    good_pcs = [x for x in analyzed if x.get("verdict") in ("VERIFIED", "CAUTION") and x.get("listing_type") == "FULL_PC"]
    unverified = [x for x in analyzed if x.get("verdict") == "UNVERIFIED"]
    flagged = [x for x in analyzed if x.get("verdict") in ("LIKELY_SCAM", "DEAD_OR_FAULTY")]

    show_gpus = good_gpus if (good_gpus or good_pcs) else [x for x in unverified if x.get("listing_type") == "GPU"]
    show_pcs = good_pcs if (good_gpus or good_pcs) else [x for x in unverified if x.get("listing_type") == "FULL_PC"]

    lines = [
        f"# Best Value NVIDIA CUDA GPUs (≥ 16 GB VRAM) in {city.title()}",
        "",
        f"*Analyzed {len(analyzed)} CUDA listings: **{len(good_gpus) + len(good_pcs)} description-verified**, {len(unverified)} uninspected, **{len(flagged)} red-flagged (scam/dead)**.*",
        "",
        "## 1. Standalone NVIDIA CUDA GPUs (Sorted by Highest VRAM per Price)",
        "",
        "| Rank | Source | GPU & Arch | VRAM | BW | Price | **GB / ₹1L** | **₹ / GB** | Notes / Verdict | Link |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]

    for idx, x in enumerate(show_gpus[:top_n], 1):
        cur = x.get("currency", "INR")
        p_str = _fmt_price(x["price"], cur)
        ppgb = _fmt_price(x["price_per_gb"], cur) + "/GB"
        unit = "GB/$1k" if cur == "USD" else "GB/₹1L"
        val_str = f"**{x['gb_per_100k']:.1f} {unit}**"
        badges = []
        if x.get("ecc"):
            badges.append("ECC")
        if x.get("fp4"):
            badges.append("FP4")
        elif x.get("fp8"):
            badges.append("FP8")
        if x.get("seller"):
            badges.append(x["seller"])
        if x.get("warranty"):
            badges.append(x["warranty"])
        badges.extend(x.get("notes", [])[:2])
        if x.get("risk_flags"):
            badges.append("⚠ " + "; ".join(x["risk_flags"]))
        note_str = " · ".join(badges).replace("|", "/")[:115] or x.get("verdict", "")
        lines.append(
            f"| {idx} | {x['source']} | {x['gpu_name']} *({x['arch']})* | **{x['vram_gb']} GB** | {x['bandwidth_gbs']} GB/s | {p_str} | {val_str} | **{ppgb}** | {note_str} | [Open]({x['url']}) |"
        )

    if show_pcs:
        lines.extend(
            [
                "",
                "## 2. Full Desktops, Workstations & GPU Servers (≥ 16 GB CUDA VRAM Included)",
                "",
                "| Rank | Source | System & GPU | GPU VRAM | Price | **GB / ₹1L** | **₹ / GB** | Notes | Link |",
                "|---|---|---|---|---|---|---|---|---|",
            ]
        )
        for idx, x in enumerate(show_pcs[:top_n], 1):
            cur = x.get("currency", "INR")
            p_str = _fmt_price(x["price"], cur)
            ppgb = _fmt_price(x["price_per_gb"], cur) + "/GB"
            unit = "GB/$1k" if cur == "USD" else "GB/₹1L"
            note_bits = ([x["seller"]] if x.get("seller") else []) + list(x.get("notes", [])[:2])
            if x.get("risk_flags"):
                note_bits.append("⚠ " + "; ".join(x["risk_flags"]))
            note_str = " · ".join(note_bits).replace("|", "/")[:110] or x.get("verdict", "")
            lines.append(
                f"| {idx} | {x['source']} | {x['title'][:58]} ({x['gpu_name']}) | **{x['vram_gb']} GB** | {p_str} | **{x['gb_per_100k']:.1f} {unit}** | **{ppgb}** | {note_str} | [Open]({x['url']}) |"
            )

    if flagged:
        lines.extend(["", "## 3. Red-Flag Scams & Dead Cards Caught (AVOID)", ""])
        for x in flagged:
            cur = x.get("currency", "INR")
            reasons = "; ".join(x.get("risk_flags", []))
            lines.append(
                f"- **[{x['verdict']}]** [{x['source']} {x['title'][:72]}]({x['url']}) — {_fmt_price(x['price'], cur)} ({x['vram_gb']} GB) — {reasons}"
            )

    lines.extend(
        [
            "",
            "## 4. In-Person Used CUDA GPU Testing Checklist",
            "1. **Check real silicon & VRAM:** Run `nvidia-smi` + `GPU-Z` (verify VRAM size, bus width, PCIe x16 link).",
            "2. **Stress VRAM + memory temps:** Run `OCCT VRAM` (90%+ allocation) or `gpu-burn`/`FurMark` for 10+ min; watch GDDR6X memory junction temp on RTX 3090.",
            "3. **Inspect power connector & PCB:** Check 12VHPWR / 12V-2x6 pins on RTX 4090/5080/5090 for melt marks.",
            "4. **Zero advance payments** — inspect and pay in person only.",
            "",
        ]
    )
    return "\n".join(lines)
