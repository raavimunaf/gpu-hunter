"""NVIDIA CUDA >=16GB GPU catalog (consumer, workstation, and data-center specs)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GpuSpec:
    key: str
    name: str
    pattern: str
    vram_gb: int
    bandwidth_gbs: int
    arch: str
    sm: str  # CUDA compute capability
    tier: str  # consumer | workstation | datacenter
    tdp_w: int
    passive: bool = False
    ecc: bool = False
    bf16: bool = True
    fp8: bool = False
    fp4: bool = False
    inr_floor_total: int = 40000  # Conservative realistic used floor (INR) for scam flagging
    note: str = ""


# Ordered from most specific patterns to broadest so regex matching picks exact SKU first.
NVIDIA_CUDA_CATALOG: tuple[GpuSpec, ...] = (
    # Data-center & Blackwell Pro
    GpuSpec("h200", "NVIDIA H200 141GB", r"\bh200\b", 141, 4800, "Hopper", "sm_90", "datacenter", 700, passive=True, ecc=True, fp8=True, inr_floor_total=1800000),
    GpuSpec("h100", "NVIDIA H100 80GB", r"\bh100\b", 80, 3350, "Hopper", "sm_90", "datacenter", 350, passive=True, ecc=True, fp8=True, inr_floor_total=1200000),
    GpuSpec("a100_80", "NVIDIA A100 80GB", r"\ba100\b(?=.*80\s*gb)|\ba100\s*80\b", 80, 2039, "Ampere DC", "sm_80", "datacenter", 300, passive=True, ecc=True, inr_floor_total=500000),
    GpuSpec("a100_40", "NVIDIA A100 40GB", r"\ba100\b", 40, 1555, "Ampere DC", "sm_80", "datacenter", 250, passive=True, ecc=True, inr_floor_total=250000),
    GpuSpec("rtx_pro_6000", "NVIDIA RTX PRO 6000 96GB", r"\brtx\s*pro\s*6000\b", 96, 1792, "Blackwell Pro", "sm_120", "workstation", 600, ecc=True, fp8=True, fp4=True, inr_floor_total=550000),
    GpuSpec("rtx_6000_ada", "NVIDIA RTX 6000 Ada 48GB", r"\brtx\s*6000\s*ada\b", 48, 960, "Ada Pro", "sm_89", "workstation", 300, ecc=True, fp8=True, inr_floor_total=400000),
    GpuSpec("l40s", "NVIDIA L40S 48GB", r"\bl40s\b", 48, 864, "Ada DC", "sm_89", "datacenter", 350, passive=True, ecc=True, fp8=True, inr_floor_total=450000),
    GpuSpec("l40", "NVIDIA L40 48GB", r"\bl40\b", 48, 864, "Ada DC", "sm_89", "datacenter", 300, passive=True, ecc=True, fp8=True, inr_floor_total=350000),
    GpuSpec("a40", "NVIDIA A40 48GB", r"\b(?:nvidia\s*)?a40\b", 48, 696, "Ampere DC", "sm_86", "datacenter", 300, passive=True, ecc=True, inr_floor_total=220000),
    GpuSpec("rtx_a6000", "NVIDIA RTX A6000 48GB", r"\b(?:rtx\s*)?a6000\b", 48, 768, "Ampere Pro", "sm_86", "workstation", 300, ecc=True, inr_floor_total=250000),
    GpuSpec("quadro_rtx_8000", "Quadro RTX 8000 48GB", r"\b(?:quadro\s*)?rtx\s*8000\b", 48, 672, "Turing Pro", "sm_75", "workstation", 260, ecc=True, bf16=False, inr_floor_total=120000, note="Turing: no native BF16/FlashAttention-2"),
    GpuSpec("v100_32", "NVIDIA Tesla V100 32GB", r"\bv100\b(?=.*32\s*gb)|\bv100\s*32\b", 32, 900, "Volta DC", "sm_70", "datacenter", 250, passive=True, ecc=True, bf16=False, inr_floor_total=65000, note="Volta: fast FP16, no BF16/FA2; needs server airflow"),
    GpuSpec("v100_16", "NVIDIA Tesla V100 16GB", r"\bv100\b", 16, 900, "Volta DC", "sm_70", "datacenter", 250, passive=True, ecc=True, bf16=False, inr_floor_total=30000, note="Volta: fast FP16, no BF16/FA2; needs server airflow"),
    GpuSpec("rtx_5090", "GeForce RTX 5090 32GB", r"\b(?:rtx\s*)?5090\b", 32, 1792, "Blackwell", "sm_120", "consumer", 575, fp8=True, fp4=True, inr_floor_total=260000),
    GpuSpec("rtx_5000_ada", "NVIDIA RTX 5000 Ada 32GB", r"\brtx\s*5000\s*ada\b", 32, 576, "Ada Pro", "sm_89", "workstation", 250, ecc=True, fp8=True, inr_floor_total=240000),
    GpuSpec("rtx_4090d_48", "GeForce RTX 4090 D 48GB (Mod/OEM)", r"\b4090\s*d\b(?=.*48\s*gb)|\b4090\b(?=.*48\s*gb)", 48, 1008, "Ada (Mod)", "sm_89", "workstation", 425, fp8=True, inr_floor_total=250000, note="OEM/modded 48GB card — high scam risk; verify in person"),
    GpuSpec("rtx_4090", "GeForce RTX 4090 24GB", r"\b(?:rtx\s*)?4090(?:\s*d)?\b", 24, 1008, "Ada", "sm_89", "consumer", 450, fp8=True, inr_floor_total=145000),
    GpuSpec("rtx_3090_ti", "GeForce RTX 3090 Ti 24GB", r"\b(?:rtx\s*)?3090\s*ti\b", 24, 1008, "Ampere", "sm_86", "consumer", 450, inr_floor_total=75000),
    GpuSpec("rtx_3090", "GeForce RTX 3090 24GB", r"\b(?:rtx\s*)?3090\b", 24, 936, "Ampere", "sm_86", "consumer", 350, inr_floor_total=68000, note="Check GDDR6X memory junction temps under load"),
    GpuSpec("rtx_pro_4000", "NVIDIA RTX PRO 4000 24GB", r"\brtx\s*(?:pro\s*4000|4000\s*pro)\b", 24, 672, "Blackwell Pro", "sm_120", "workstation", 140, ecc=True, fp8=True, fp4=True, inr_floor_total=220000),
    GpuSpec("rtx_a5500", "NVIDIA RTX A5500 24GB", r"\b(?:rtx\s*)?a5500\b", 24, 768, "Ampere Pro", "sm_86", "workstation", 230, ecc=True, inr_floor_total=140000),
    GpuSpec("rtx_a5000", "NVIDIA RTX A5000 24GB", r"\b(?:rtx\s*)?a5000\b", 24, 768, "Ampere Pro", "sm_86", "workstation", 230, ecc=True, inr_floor_total=95000),
    GpuSpec("quadro_rtx_6000", "Quadro RTX 6000 24GB", r"\bquadro\s*rtx\s*6000\b", 24, 672, "Turing Pro", "sm_75", "workstation", 260, ecc=True, bf16=False, inr_floor_total=70000),
    GpuSpec("quadro_p6000", "Quadro P6000 24GB", r"\b(?:quadro\s*)?p6000\b", 24, 432, "Pascal Pro", "sm_61", "workstation", 250, bf16=False, inr_floor_total=35000, note="Pascal: slow FP16, no BF16/FlashAttention"),
    GpuSpec("tesla_p40", "NVIDIA Tesla P40 24GB", r"\b(?:tesla\s*)?p40\b", 24, 346, "Pascal DC", "sm_61", "datacenter", 250, passive=True, ecc=True, bf16=False, inr_floor_total=18000, note="Pascal: great INT4/GGUF VRAM/₹, slow FP16, needs 3D shroud/blower"),
    GpuSpec("tesla_m40", "NVIDIA Tesla M40 24GB", r"\b(?:tesla\s*)?m40\b(?=.*24\s*gb)|\btesla\s*m40\b", 24, 288, "Maxwell DC", "sm_52", "datacenter", 250, passive=True, ecc=True, bf16=False, inr_floor_total=10000, note="Legacy Maxwell sm_52 — poor modern CUDA support"),
    GpuSpec("a30", "NVIDIA A30 24GB", r"\b(?:nvidia\s*|tesla\s*)a30\b", 24, 933, "Ampere DC", "sm_80", "datacenter", 165, passive=True, ecc=True, inr_floor_total=150000),
    GpuSpec("a10", "NVIDIA A10 24GB", r"\b(?:nvidia\s*|tesla\s*)a10g?\b", 24, 600, "Ampere DC", "sm_86", "datacenter", 150, passive=True, ecc=True, inr_floor_total=110000),
    GpuSpec("l4", "NVIDIA L4 24GB", r"\b(?:nvidia\s*|tesla\s*)l4\b", 24, 300, "Ada DC", "sm_89", "datacenter", 72, passive=True, ecc=True, fp8=True, inr_floor_total=140000),
    GpuSpec("rtx_4500_ada", "NVIDIA RTX 4500 Ada 24GB", r"\brtx\s*4500\s*ada\b", 24, 432, "Ada Pro", "sm_89", "workstation", 210, ecc=True, fp8=True, inr_floor_total=160000),
    GpuSpec("rtx_a4500", "NVIDIA RTX A4500 20GB", r"\b(?:rtx\s*)?a4500\b", 20, 640, "Ampere Pro", "sm_86", "workstation", 200, ecc=True, inr_floor_total=75000),
    GpuSpec("rtx_4000_ada", "NVIDIA RTX 4000 Ada 20GB", r"\brtx\s*4000\s*ada\b", 20, 360, "Ada Pro", "sm_89", "workstation", 130, ecc=True, fp8=True, inr_floor_total=95000),
    GpuSpec("rtx_a4000", "NVIDIA RTX A4000 16GB", r"\b(?:rtx\s*)?a4000\b", 16, 448, "Ampere Pro", "sm_86", "workstation", 140, ecc=True, inr_floor_total=42000, note="Single-slot 140W blower + ECC — easy to stack"),
    GpuSpec("tesla_t4", "NVIDIA Tesla T4 16GB", r"\b(?:tesla|nvidia)\s*t4\b", 16, 320, "Turing DC", "sm_75", "datacenter", 70, passive=True, ecc=True, bf16=False, inr_floor_total=35000, note="70W low-profile passive DC card"),
    GpuSpec("tesla_p100", "NVIDIA Tesla P100 16GB", r"\b(?:tesla\s*)?p100\b", 16, 732, "Pascal DC", "sm_60", "datacenter", 250, passive=True, ecc=True, bf16=False, inr_floor_total=14000, note="HBM2 732 GB/s, Pascal sm_60 (no BF16/FA2)"),
    GpuSpec("quadro_rtx_5000", "Quadro RTX 5000 16GB", r"\bquadro\s*rtx\s*5000\b", 16, 448, "Turing Pro", "sm_75", "workstation", 265, ecc=True, bf16=False, inr_floor_total=40000),
    GpuSpec("quadro_p5000", "Quadro P5000 16GB", r"\b(?:quadro\s*)?p5000\b", 16, 288, "Pascal Pro", "sm_61", "workstation", 180, bf16=False, inr_floor_total=22000),
    GpuSpec("rtx_5080", "GeForce RTX 5080 16GB", r"\b(?:rtx\s*)?5080\b", 16, 960, "Blackwell", "sm_120", "consumer", 360, fp8=True, fp4=True, inr_floor_total=115000),
    GpuSpec("rtx_5070_ti", "GeForce RTX 5070 Ti 16GB", r"\b(?:rtx\s*)?5070\s*ti\b", 16, 896, "Blackwell", "sm_120", "consumer", 300, fp8=True, fp4=True, inr_floor_total=85000),
    GpuSpec("rtx_5060_ti_16", "GeForce RTX 5060 Ti 16GB", r"\b(?:rtx\s*)?5060\s*ti\b", 16, 448, "Blackwell", "sm_120", "consumer", 180, fp8=True, fp4=True, inr_floor_total=52000),
    GpuSpec("rtx_4080_super", "GeForce RTX 4080 Super 16GB", r"\b(?:rtx\s*)?4080\s*super\b", 16, 736, "Ada", "sm_89", "consumer", 320, fp8=True, inr_floor_total=80000),
    GpuSpec("rtx_4080", "GeForce RTX 4080 16GB", r"\b(?:rtx\s*)?4080\b", 16, 717, "Ada", "sm_89", "consumer", 320, fp8=True, inr_floor_total=75000),
    GpuSpec("rtx_4070_ti_super", "GeForce RTX 4070 Ti Super 16GB", r"\b(?:rtx\s*)?4070\s*ti\s*super\b", 16, 672, "Ada", "sm_89", "consumer", 285, fp8=True, inr_floor_total=68000),
    GpuSpec("rtx_4060_ti_16", "GeForce RTX 4060 Ti 16GB", r"\b(?:rtx\s*)?4060\s*ti\b", 16, 288, "Ada", "sm_89", "consumer", 165, fp8=True, inr_floor_total=32000),
)
