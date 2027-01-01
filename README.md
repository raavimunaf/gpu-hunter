# gpu-hunter

Hunt **≥ 16 GB NVIDIA CUDA GPUs** (consumer RTX, workstation RTX A-series / Ada / PRO, data-center Tesla / A100 / L40S / H100, and full desktop/server rigs) on **Facebook Marketplace** and **OLX**, ranked by **VRAM per price** — with automated description inspection to catch **dead cards & bulk bait scams** via **BrowserMCP**.

![gpu-hunter workflow](assets/demo.gif)

**Zero external dependencies** — pure Python 3 stdlib + a portable `SKILL.md` for Claude Code, Codex, Antigravity, or Cursor.

## Why?

When you're building a local LLM or AI/3D rig on a budget, **CUDA VRAM per rupee/dollar** and **memory bandwidth** are everything — and used classifieds are a minefield:

- **VRAM vs. system RAM confusion:** Desktop listings scream `"64GB RAM"` while hiding a 12 GB GPU inside. `gpu-hunter` maps 40+ NVIDIA CUDA SKUs (`RTX 3090/4090/5090`, `4060 Ti/5060 Ti 16GB`, `4070 Ti Super`, `5070 Ti`, `5080`, `RTX A4000/A5000/A6000`, `RTX PRO 4000/6000`, `Tesla P40/P100/V100/T4`, `A10/A30/A40/A100`, `L4/L40S`, `H100/H200`) to exact VRAM, bandwidth (`GB/s`), compute capability (`sm_xx`), ECC, BF16/FP8/FP4, TDP, and passive-cooling warnings.
- **Dead cards & eBay-scraped scams:** Automatically opens top listings via BrowserMCP to read full descriptions and seller history, catching `"Non-Function"` dead Quadro cards, eBay category boilerplate (`Computers/Tablets & Networking >`), brand-new accounts with 70–100+ listings, and impossible prices (like a `"sealed"` RTX 5090 at 10% retail).
- **Hidden details in descriptions:** Surfaces multi-unit stock (`"2 nos available"` for instant 48 GB dual-3090 builds), missing SSDs in full PCs, and remaining warranty.

## Quick Start

```bash
git clone https://github.com/raavimunaf/gpu-hunter.git
cd gpu-hunter
chmod +x gpu_hunter.py ghunt.sh test.sh demo.sh

# Browse the built-in >=16GB NVIDIA CUDA GPU catalog
./ghunt.sh catalog

# Run the offline end-to-end demo on anonymized fixtures
./demo.sh
```

Or install as a CLI command (zero dependencies):

```bash
pip install .
gpu-hunter --help
```

## BrowserMCP Setup

Add [Browser MCP](https://browsermcp.io) to your agent's MCP config, pair the Chrome extension, and keep Facebook Marketplace + OLX open in Chrome:

```json
{
  "mcpServers": {
    "browsermcp": {
      "command": "npx",
      "args": ["-y", "@browsermcp/mcp@latest"]
    }
  }
}
```

## 5-Step Workflow

### 1. Generate BrowserMCP search scripts for your city
```bash
./ghunt.sh search-cmd --city mumbai --fb-tab <FB_TAB_ID> --olx-tab <OLX_TAB_ID> --out work/scripts
```
Built-in presets: `mumbai`, `mumbai+pune`, `bengaluru`, `delhi`, `pune`, `hyderabad` (or pass `--fb-slug` / `--olx-slug`).

### 2. Ingest, filter to NVIDIA CUDA ≥ 16 GB VRAM, and rank by VRAM per price
```bash
./ghunt.sh ingest work/fb_raw.txt work/olx_raw.txt --city mumbai --min-vram 16 --out work
```
Automatically drops AMD/Intel GPUs, 8 GB variants (`4060 Ti 8GB`, `5060 Ti 8GB`, Turing `Quadro RTX 4000 8GB`), and gaming laptops, while keeping both standalone cards and complete desktops/servers (`--gpu-only` to skip full PCs).

### 3. Generate description-inspection scripts for the top candidates
```bash
./ghunt.sh inspect-cmd work/candidates.json --limit 18 --fb-tab <FB_TAB_ID> --olx-tab <OLX_TAB_ID> --out work/scripts
```
Auto-clicks Facebook `"See more"` and captures OLX seller account age + total ads listed.

### 4. Analyze descriptions, flag scams/dead cards, and output the Markdown report
```bash
./ghunt.sh analyze work/candidates.json \
  --descriptions work/fb_descs.txt work/olx_descs.txt \
  --city mumbai --out work
```
Writes `work/gpus_analyzed.json` and `work/mumbai-cuda-gpu-deals.md` sorted by **GB per ₹1L** (and `₹/GB`), separating verified standalone GPUs, full desktop/server rigs, and red-flagged `DEAD_OR_FAULTY` / `LIKELY_SCAM` listings — plus an in-person `nvidia-smi` / `OCCT VRAM` testing checklist.

### 5. Optional — Share the report on WhatsApp Web
```bash
./ghunt.sh share-cmd work/mumbai-cuda-gpu-deals.md --tab-id <WHATSAPP_TAB_ID>
```

## Use as an AI Agent Skill

Drop [skills/gpu-hunter/SKILL.md](skills/gpu-hunter/SKILL.md) into your agent's skills folder so Claude Code, Codex, Antigravity, or Cursor can run the full hunt automatically via BrowserMCP.

## Safety & Design

- **Read-only browsing:** never messages sellers or initiates purchases.
- **No CAPTCHA bypass:** stops immediately for human handling if a site shows a login gate or CAPTCHA.
- **Zero dependencies:** pure Python 3 stdlib.

## Running Tests

```bash
./test.sh
# or: python3 -m unittest discover -s tests -v
```

## License

[MIT](LICENSE)
