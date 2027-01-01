import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from gpu_hunter.parser import detect_cuda_gpu


class TestGpuHunter(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.work = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(ROOT / "gpu_hunter.py"), *args],
            text=True,
            capture_output=True,
            timeout=15,
        )

    def test_cuda_only_and_16gb_floor_filters(self) -> None:
        # Reject AMD, 8GB 4060 Ti / 5060 Ti, Turing Quadro RTX 4000 8GB, laptops
        self.assertIsNone(detect_cuda_gpu("AMD Radeon RX 7900 XTX 24GB"))
        self.assertIsNone(detect_cuda_gpu("RTX 4060 Ti 8GB Graphics Card"))
        self.assertIsNone(detect_cuda_gpu("NVIDIA Quadro RTX 4000 8GB"))
        self.assertIsNone(detect_cuda_gpu("Gaming Laptop i9 RTX 4090 16GB"))

        # Accept >=16GB CUDA consumer, workstation, data-center, and dual-GPU
        spec, cnt = detect_cuda_gpu("Nvidia Quadro RTX A4000 16GB Graphics Card")
        self.assertEqual((spec.key, spec.vram_gb, cnt), ("rtx_a4000", 16, 1))

        spec2, cnt2 = detect_cuda_gpu("Dual RTX 3090 24GB AI Server")
        self.assertEqual((spec2.key, spec2.vram_gb * cnt2, cnt2), ("rtx_3090", 48, 2))

        spec3, cnt3 = detect_cuda_gpu("NVIDIA Tesla P40 24GB PCIe")
        self.assertEqual((spec3.key, spec3.vram_gb, spec3.passive), ("tesla_p40", 24, True))

        spec4, _ = detect_cuda_gpu("NVIDIA A100 80GB SXM/PCIe")
        self.assertEqual((spec4.key, spec4.vram_gb), ("a100_80", 80))

    def test_ingest_and_analyze_separates_verified_dead_and_scams(self) -> None:
        r_in = self.run_cli(
            "ingest",
            str(ROOT / "examples" / "sample_search.json"),
            "--city",
            "mumbai+pune",
            "--min-vram",
            "16",
            "--out",
            str(self.work),
            "--json",
        )
        self.assertEqual(r_in.returncode, 0, r_in.stderr)
        stats = json.loads(r_in.stdout)
        # 9 raw -> minus 1 AMD RX 6800 XT, minus 1 8GB 4060 Ti = 7 CUDA >=16GB candidates (5 GPUs, 2 PCs)
        self.assertEqual(stats["total"], 7)
        self.assertEqual(stats["standalone_gpus"], 5)
        self.assertEqual(stats["full_pcs"], 2)

        r_an = self.run_cli(
            "analyze",
            str(self.work / "candidates.json"),
            "--descriptions",
            str(ROOT / "examples" / "sample_descriptions.json"),
            "--city",
            "mumbai",
            "--ref-year",
            "2027",
            "--out",
            str(self.work),
            "--json",
        )
        self.assertEqual(r_an.returncode, 0, r_an.stderr)
        counts = json.loads(r_an.stdout)["counts"]
        self.assertEqual(counts.get("VERIFIED"), 5)
        self.assertEqual(counts.get("DEAD_OR_FAULTY"), 1)
        self.assertEqual(counts.get("LIKELY_SCAM"), 1)

        analyzed = json.loads((self.work / "gpus_analyzed.json").read_text(encoding="utf-8"))
        by_url = {x["url"]: x for x in analyzed}

        # Verified multi-unit 3090 detects "2 units available"
        z3090 = by_url["https://www.facebook.com/marketplace/item/200002/"]
        self.assertEqual(z3090["gb_per_100k"], 22.9)
        self.assertTrue(any("2 units available" in n for n in z3090["notes"]))

        # Full PC detects "No SSD/NVMe included" and does NOT confuse 64GB DDR4 with GPU VRAM
        pc = by_url["https://www.facebook.com/marketplace/item/200003/"]
        self.assertEqual(pc["listing_type"], "FULL_PC")
        self.assertEqual(pc["vram_gb"], 24)
        self.assertTrue(any("No SSD" in n for n in pc["notes"]))

        # Dead Quadro RTX 8000 caught
        self.assertEqual(by_url["https://www.olx.in/item/sample-quadro-dead-iid-800001"]["verdict"], "DEAD_OR_FAULTY")

        # eBay-scraped bulk scam 4090 D 48GB caught
        scam = by_url["https://www.olx.in/item/sample-4090d-scam-iid-800002"]
        self.assertEqual(scam["verdict"], "LIKELY_SCAM")
        self.assertTrue(any("eBay" in f for f in scam["risk_flags"]))
        self.assertTrue(any("Recent account" in f for f in scam["risk_flags"]))

        md = (self.work / "mumbai-cuda-gpu-deals.md").read_text(encoding="utf-8")
        self.assertIn("26.7 GB/₹1L", md)
        self.assertIn("Red-Flag Scams & Dead Cards", md)
        self.assertIn("nvidia-smi", md)

    def test_catalog_scripts_and_shell_wrapper(self) -> None:
        r_cat = subprocess.run([str(ROOT / "ghunt.sh"), "catalog"], text=True, capture_output=True, timeout=10)
        self.assertEqual(r_cat.returncode, 0, r_cat.stderr)
        self.assertIn("NVIDIA Tesla P40 24GB", r_cat.stdout)
        self.assertIn("NVIDIA RTX A6000 48GB", r_cat.stdout)

        r_sc = self.run_cli("search-cmd", "--city", "mumbai", "--fb-tab", "10", "--olx-tab", "20", "--out", str(self.work / "s"))
        self.assertEqual(r_sc.returncode, 0, r_sc.stderr)
        self.assertIn("rtx%203090", (self.work / "s" / "fb_search.txt").read_text(encoding="utf-8"))
        self.assertIn("q-rtx-a6000", (self.work / "s" / "olx_search.txt").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
