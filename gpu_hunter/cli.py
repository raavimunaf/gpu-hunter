"""CLI entrypoint for gpu-hunter (zero external dependencies)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .analyzer import merge_and_analyze, render_gpu_report_markdown
from .browser_scripts import (
    CITY_PRESETS,
    generate_inspect_commands,
    generate_search_commands,
    generate_whatsapp_share_commands,
)
from .catalog import NVIDIA_CUDA_CATALOG
from .parser import candidates_to_dicts, ingest_gpu_dumps, parse_dump_file


def _write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def cmd_catalog(_args: argparse.Namespace) -> int:
    print(f"{'GPU':34s} {'VRAM':>5s} {'BW':>9s} {'Arch':14s} {'SM':6s} {'Tier':11s} {'TDP':>5s}")
    print("-" * 92)
    for s in NVIDIA_CUDA_CATALOG:
        print(f"{s.name:34s} {s.vram_gb:3d}GB {s.bandwidth_gbs:5d}GB/s {s.arch:14s} {s.sm:6s} {s.tier:11s} {s.tdp_w:4d}W")
    return 0


def cmd_search_cmd(args: argparse.Namespace) -> int:
    scripts = generate_search_commands(
        city=args.city,
        fb_slug=args.fb_slug,
        olx_slug=args.olx_slug,
        fb_tab_id=args.fb_tab,
        olx_tab_id=args.olx_tab,
    )
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    for fname, content in scripts.items():
        fp = out_dir / fname
        fp.write_text(content, encoding="utf-8")
        print(f"Wrote {fp}")
    return 0


def cmd_ingest(args: argparse.Namespace) -> int:
    raw_blocks: list[object] = []
    for p_str in args.dumps:
        raw_blocks.extend(parse_dump_file(Path(p_str)))

    preset = CITY_PRESETS.get(args.city.lower(), {})
    city_kws = args.city_keywords if args.city_keywords else (preset.get("keywords") or ([args.city] if args.city != "any" else []))

    cands = ingest_gpu_dumps(
        raw_blocks,
        city_keywords=city_kws,
        min_vram=args.min_vram,
        min_price=args.min_price,
        max_price=args.max_price,
        include_desktops=not args.gpu_only,
    )
    dicts = candidates_to_dicts(cands)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "candidates.json", dicts)

    gpus = sum(1 for c in dicts if c["listing_type"] == "GPU")
    pcs = len(dicts) - gpus
    if args.json:
        print(json.dumps({"total": len(dicts), "standalone_gpus": gpus, "full_pcs": pcs}, indent=2))
    else:
        print(f"Extracted {len(dicts)} NVIDIA CUDA >= {args.min_vram}GB candidates ({gpus} GPUs, {pcs} full desktops/servers).")
        print(f"Wrote {out_dir / 'candidates.json'}")
    return 0


def cmd_inspect_cmd(args: argparse.Namespace) -> int:
    cands = json.loads(Path(args.candidates).read_text(encoding="utf-8"))
    scripts = generate_inspect_commands(
        cands,
        limit=args.limit,
        fb_tab_id=args.fb_tab,
        olx_tab_id=args.olx_tab,
    )
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    for fname, content in scripts.items():
        fp = out_dir / fname
        fp.write_text(content, encoding="utf-8")
        print(f"Wrote {fp}")
    return 0


def cmd_analyze(args: argparse.Namespace) -> int:
    cands = json.loads(Path(args.candidates).read_text(encoding="utf-8"))
    descs: list[dict[str, object]] = []
    for p_str in args.descriptions or []:
        for blk in parse_dump_file(Path(p_str)):
            if isinstance(blk, list):
                descs.extend(x for x in blk if isinstance(x, dict))
            elif isinstance(blk, dict):
                descs.append(blk)

    analyzed = merge_and_analyze(cands, descs, reference_year=args.ref_year)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "gpus_analyzed.json", analyzed)
    slug = args.city.lower().replace("+", "-")
    md_path = out_dir / f"{slug}-cuda-gpu-deals.md"
    md_path.write_text(render_gpu_report_markdown(analyzed, city=args.city, top_n=args.top), encoding="utf-8")

    counts: dict[str, int] = {}
    for x in analyzed:
        v = str(x.get("verdict", "UNVERIFIED"))
        counts[v] = counts.get(v, 0) + 1

    if args.json:
        print(json.dumps({"counts": counts, "report": str(md_path)}, indent=2))
    else:
        print(f"Analyzed {len(analyzed)} CUDA listings -> {counts}")
        print(f"Wrote {out_dir / 'gpus_analyzed.json'} and {md_path}")
    return 0


def cmd_share_cmd(args: argparse.Namespace) -> int:
    sys.stdout.write(generate_whatsapp_share_commands(Path(args.report_md), tab_id=args.tab_id))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="gpu-hunter",
        description="Hunt >=16GB NVIDIA CUDA GPUs (consumer, workstation, data-center & full rigs) on FB Marketplace & OLX ranked by VRAM per price, with description-verified scam & dead-card detection.",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    cat = sub.add_parser("catalog", help="List all supported >=16GB NVIDIA CUDA GPUs (VRAM, bandwidth, arch, SM)")
    cat.set_defaults(func=cmd_catalog)

    sc = sub.add_parser("search-cmd", help="Generate BrowserMCP search scripts for FB Marketplace & OLX")
    sc.add_argument("--city", default="mumbai", help="City preset (mumbai, mumbai+pune, bengaluru, delhi, pune, hyderabad)")
    sc.add_argument("--fb-slug", default=None)
    sc.add_argument("--olx-slug", default=None)
    sc.add_argument("--fb-tab", default=None)
    sc.add_argument("--olx-tab", default=None)
    sc.add_argument("--out", default="work/scripts")
    sc.set_defaults(func=cmd_search_cmd)

    ig = sub.add_parser("ingest", help="Parse, filter (>=16GB NVIDIA CUDA), and sort dumps by VRAM per price")
    ig.add_argument("dumps", nargs="+", help="One or more JSON or raw BrowserMCP output files")
    ig.add_argument("--city", default="mumbai", help="City preset (or 'any')")
    ig.add_argument("--city-keywords", nargs="*", default=None)
    ig.add_argument("--min-vram", type=int, default=16, help="Minimum GPU VRAM in GB (default: 16)")
    ig.add_argument("--min-price", type=int, default=5000)
    ig.add_argument("--max-price", type=int, default=None)
    ig.add_argument("--gpu-only", action="store_true", help="Exclude full desktop PCs / workstations / servers")
    ig.add_argument("--out", default="work")
    ig.add_argument("--json", action="store_true")
    ig.set_defaults(func=cmd_ingest)

    ic = sub.add_parser("inspect-cmd", help="Generate BrowserMCP scripts to read full descriptions for top candidates")
    ic.add_argument("candidates", help="Path to work/candidates.json")
    ic.add_argument("--limit", type=int, default=18)
    ic.add_argument("--fb-tab", default=None)
    ic.add_argument("--olx-tab", default=None)
    ic.add_argument("--out", default="work/scripts")
    ic.set_defaults(func=cmd_inspect_cmd)

    an = sub.add_parser("analyze", help="Merge descriptions, catch scams & dead cards, and write ranked Markdown report")
    an.add_argument("candidates", help="Path to work/candidates.json")
    an.add_argument("--descriptions", nargs="*", default=[])
    an.add_argument("--city", default="mumbai")
    an.add_argument("--top", type=int, default=20)
    an.add_argument("--ref-year", type=int, default=None)
    an.add_argument("--out", default="work")
    an.add_argument("--json", action="store_true")
    an.set_defaults(func=cmd_analyze)

    sh = sub.add_parser("share-cmd", help="Print BrowserMCP WhatsApp Web document-upload commands for the report")
    sh.add_argument("report_md", help="Path to generated markdown report")
    sh.add_argument("--tab-id", default=None)
    sh.set_defaults(func=cmd_share_cmd)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
