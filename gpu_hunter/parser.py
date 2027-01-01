"""NVIDIA CUDA GPU & desktop rig parser (strict >=16GB VRAM, VRAM-per-price ranker)."""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .catalog import NVIDIA_CUDA_CATALOG, GpuSpec

LAPTOP_OR_JUNK_RE = re.compile(
    r"\b(?:laptop|macbook|notebook|zephyrus|strix\s*scar|alienware\s*m1|predator\s*helios|legion\s*pro|aorus\s*17x|auros\s*17x|razer\s*blade|thinkpad|hp\s*omen|msi\s*raider|msi\s*titan|loq\s*lenovo|tuf\s*gaming\s*laptop|nitro\s*5|iphone|ipad|scooty|scooter|bike|tesla\s*model|car\b|flat\b|bhk\b|waterblock\s*only|empty\s*box|box\s*only)\b",
    re.IGNORECASE,
)

NON_CUDA_GPU_RE = re.compile(r"\b(?:rx\s*\d{4}|radeon|amd\s*rx|arc\s*a\d{3}|instinct\s*mi\d+)\b", re.IGNORECASE)
PRICE_RE = re.compile(r"(?:₹|rs\.?|inr|\$)\s*([\d,]+)", re.IGNORECASE)
DESKTOP_HINT_RE = re.compile(
    r"\b(?:gaming\s*pc|editing\s*pc|ai\s*pc|custom\s*pc|full\s*pc|workstation|server|rig\b|ryzen\s*\d|i9[- ]|i7[- ]|xeon|threadripper|ddr[45]|1250\s*w|1000\s*w|850\s*w|smps|cabinet|motherboard)\b",
    re.IGNORECASE,
)


@dataclass
class GpuCandidate:
    source: str  # FB | OLX | OTHER
    url: str
    title: str
    location: str
    price: int
    currency: str = "INR"
    listing_type: str = "GPU"  # GPU | FULL_PC
    gpu_key: str = ""
    gpu_name: str = ""
    gpu_tier: str = "consumer"  # consumer | workstation | datacenter
    arch: str = ""
    sm: str = ""
    gpu_count: int = 1
    vram_gb: int = 0
    bandwidth_gbs: int = 0
    tdp_w: int = 0
    passive: bool = False
    ecc: bool = False
    bf16: bool = True
    fp8: bool = False
    fp4: bool = False
    price_per_gb: int = 0
    gb_per_100k: float = 0.0  # GB of VRAM per ₹1,00,000 (or per $1,000 if USD)
    query: str = ""
    raw_text: str = ""
    description: str = ""
    seller: str = ""
    seller_since: str = ""
    seller_items_listed: int | None = None
    warranty: str | None = None
    verdict: str = "UNVERIFIED"  # VERIFIED | CAUTION | DEAD_OR_FAULTY | LIKELY_SCAM | UNVERIFIED
    risk_flags: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def parse_price(lines_or_text: str | list[str], *, min_price: int = 5000) -> tuple[int | None, str]:
    lines = lines_or_text if isinstance(lines_or_text, list) else lines_or_text.splitlines()
    for ln in lines:
        for m in PRICE_RE.finditer(ln):
            val = int(m.group(1).replace(",", ""))
            if val >= min_price:
                cur = "USD" if "$" in m.group(0) else "INR"
                return val, cur
    return None, "INR"


def detect_cuda_gpu(text: str, *, include_laptops: bool = False) -> tuple[GpuSpec, int] | None:
    """Match an NVIDIA CUDA >=16GB GPU SKU without confusing system RAM or 8GB variants."""
    if not include_laptops and LAPTOP_OR_JUNK_RE.search(text):
        return None
    if NON_CUDA_GPU_RE.search(text) and not re.search(r"\b(?:rtx\s*(?:3090|4090|5090|4080|5080|5070|5060|4070|a\d{4})|tesla|quadro|a100|h100)\b", text, re.I):
        return None

    # Exclude 8GB variants of cards that exist in both 8GB and 16GB SKUs
    if re.search(r"\b(4060\s*ti|5060\s*ti)\b", text, re.I):
        if re.search(r"\b8\s*gb\b", text, re.I) or not re.search(r"\b16\s*gb\b", text, re.I):
            return None
    # Exclude Turing Quadro RTX 4000 8GB (different from RTX A4000 16GB / RTX 4000 Ada 20GB / RTX PRO 4000 24GB)
    if re.search(r"\bquadro\s*rtx\s*4000\b", text, re.I) and not re.search(r"\b(?:a4000|ada|pro|16\s*gb|20\s*gb|24\s*gb)\b", text, re.I):
        return None

    for spec in NVIDIA_CUDA_CATALOG:
        if re.search(spec.pattern, text, re.IGNORECASE):
            # Multi-GPU check (only count explicit multi-GPU phrases, not "2x 16GB DDR5"!)
            gpu_count = 1
            if re.search(r"\b(?:2\s*x|x\s*2|dual|two)\s*(?:rtx|nvidia|gpu|3090|4090|5090|a4000|a5000|a6000|v100|a100|p40)\b", text, re.I):
                gpu_count = 2
            elif re.search(r"\b(?:4\s*x|x\s*4|quad)\s*(?:rtx|nvidia|gpu|3090|4090|a4000|a5000|a6000|v100|a100|p40)\b", text, re.I):
                gpu_count = 4
            return spec, gpu_count
    return None


def compute_value_metrics(price: int, vram_gb: int, currency: str) -> tuple[int, float]:
    ppgb = round(price / vram_gb)
    denom = 1000.0 if currency == "USD" else 100000.0
    gb_per_unit = round(vram_gb / (price / denom), 1)
    return ppgb, gb_per_unit


def matches_city(text: str, city_keywords: list[str]) -> bool:
    if not city_keywords:
        return True
    low = text.lower()
    return any(kw.lower() in low for kw in city_keywords)


def ingest_gpu_dumps(
    raw_inputs: list[Any],
    *,
    city_keywords: list[str] | None = None,
    min_vram: int = 16,
    min_price: int = 5000,
    max_price: int | None = None,
    include_desktops: bool = True,
) -> list[GpuCandidate]:
    """Parse, deduplicate, filter (>=min_vram NVIDIA CUDA), and sort by best VRAM per price."""
    seen: dict[str, dict[str, Any]] = {}
    for raw in raw_inputs:
        blocks = raw if isinstance(raw, list) else [raw]
        for block in blocks:
            if not isinstance(block, dict):
                continue
            q = str(block.get("q") or block.get("query") or "")
            items = block.get("items") if isinstance(block.get("items"), list) else [block]
            for it in items:
                if not isinstance(it, dict):
                    continue
                href = str(it.get("href") or it.get("url") or "").split("?")[0].strip()
                if not href or href in seen:
                    continue
                lines = it.get("lines")
                if not isinstance(lines, list):
                    lines = [str(it.get("price_text") or ""), str(it.get("title") or ""), str(it.get("location") or "")]
                seen[href] = {"href": href, "q": q, "lines": [str(x).strip() for x in lines if str(x).strip()]}

    cands: list[GpuCandidate] = []
    for href, entry in seen.items():
        lines = entry["lines"]
        joined = " | ".join(lines)

        if city_keywords and not matches_city(joined, city_keywords):
            continue

        det = detect_cuda_gpu(joined)
        if not det:
            continue
        spec, gpu_count = det
        total_vram = spec.vram_gb * gpu_count
        if total_vram < min_vram:
            continue

        is_pc = bool(DESKTOP_HINT_RE.search(joined))
        if is_pc and not include_desktops:
            continue

        price, currency = parse_price(lines, min_price=min_price)
        if price is None:
            continue
        if max_price is not None and price > max_price:
            continue

        ppgb, gb_per_unit = compute_value_metrics(price, total_vram, currency)
        src = "FB" if "facebook.com" in href else ("OLX" if "olx." in href else "OTHER")

        non_price = [
            ln
            for ln in lines
            if not re.match(r"^(?:FEATURED|Just listed|TODAY|YESTERDAY|\d+\s+DAYS?\s+AGO|[A-Z]{3}\s+\d+|₹\s*[\d,]+|\$\s*[\d,]+)$", ln, re.I)
        ]
        title = non_price[0] if non_price else joined[:100]
        location = non_price[-1] if len(non_price) >= 2 else ""

        notes: list[str] = []
        if spec.note:
            notes.append(spec.note)
        if spec.passive:
            notes.append("Passive cooling (needs server airflow / blower shroud)")

        cands.append(
            GpuCandidate(
                source=src,
                url=href,
                title=title[:160],
                location=location[:80],
                price=price,
                currency=currency,
                listing_type="FULL_PC" if is_pc else "GPU",
                gpu_key=spec.key,
                gpu_name=f"{gpu_count}x {spec.name}" if gpu_count > 1 else spec.name,
                gpu_tier=spec.tier,
                arch=spec.arch,
                sm=spec.sm,
                gpu_count=gpu_count,
                vram_gb=total_vram,
                bandwidth_gbs=spec.bandwidth_gbs,
                tdp_w=spec.tdp_w * gpu_count,
                passive=spec.passive,
                ecc=spec.ecc,
                bf16=spec.bf16,
                fp8=spec.fp8,
                fp4=spec.fp4,
                price_per_gb=ppgb,
                gb_per_100k=gb_per_unit,
                query=entry["q"],
                raw_text=joined,
                notes=notes,
            )
        )

    # Sort by highest VRAM per rupee (lowest ₹/GB), breaking ties by higher total VRAM
    cands.sort(key=lambda c: (c.price_per_gb, -c.vram_gb, c.price))
    return cands


def parse_dump_file(path: Path) -> list[Any]:
    text = path.read_text(encoding="utf-8").strip()
    try:
        return [json.loads(text)]
    except json.JSONDecodeError:
        blocks: list[Any] = []
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("{") and line.endswith("}"):
                try:
                    blocks.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        if not blocks:
            raise ValueError(f"Could not parse JSON blocks from {path}")
        return blocks


def candidates_to_dicts(cands: list[GpuCandidate]) -> list[dict[str, Any]]:
    return [asdict(c) for c in cands]
