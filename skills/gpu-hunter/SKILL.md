---
name: gpu-hunter
description: >-
  Hunt >=16GB NVIDIA CUDA GPUs (consumer, workstation, data-center cards, and
  complete desktop/server rigs) on Facebook Marketplace and OLX via BrowserMCP,
  inspect full descriptions to catch dead/scam listings, rank by VRAM per price,
  and output a verified Markdown buying guide.
---

# gpu-hunter Agent Skill

Use this workflow when a user wants to hunt **NVIDIA CUDA GPUs (≥ 16 GB VRAM)** —
including consumer RTX, workstation RTX A-series / Ada / PRO, data-center Tesla / A100 /
L40 / H100, and complete desktop/server rigs — across open Chrome tabs (**BrowserMCP**).

## Hard Rules
1. **CUDA & ≥ 16 GB VRAM strict filter:** Exclude AMD/Intel cards, gaming laptops (unless requested), and 8/10/12 GB cards. Never confuse desktop system RAM (e.g. 64 GB DDR4) with GPU VRAM.
2. **Read-only browsing:** Never message sellers or initiate purchases unless explicitly asked.
3. **Never bypass CAPTCHAs or login walls:** Stop immediately if either site presents one.
4. **Always open descriptions on top deals:** Never trust a search card alone — descriptions expose dead/non-functional cards, eBay-scraped bulk bait accounts, missing SSDs, and multi-unit inventory.

## 5-Step Workflow
1. Run `tab list` in BrowserMCP to get Facebook Marketplace and OLX tab IDs, then:
   ```bash
   ./ghunt.sh search-cmd --city mumbai --fb-tab <FB_TAB> --olx-tab <OLX_TAB> --out work/scripts
   ```
   Execute `fb_search.txt` and `olx_search.txt` in BrowserMCP and save outputs to `work/fb_raw.txt` and `work/olx_raw.txt`.
2. Ingest, filter to NVIDIA CUDA ≥ 16 GB VRAM, and pre-rank by VRAM per rupee/dollar:
   ```bash
   ./ghunt.sh ingest work/fb_raw.txt work/olx_raw.txt --city mumbai --min-vram 16 --out work
   ```
3. Generate description-inspection scripts for the top candidates:
   ```bash
   ./ghunt.sh inspect-cmd work/candidates.json --limit 18 --fb-tab <FB_TAB> --olx-tab <OLX_TAB> --out work/scripts
   ```
   Run them in BrowserMCP and save outputs to `work/fb_descs.txt` and `work/olx_descs.txt`.
4. Merge descriptions, separate scams/dead cards from verified bargains, and render the Markdown report:
   ```bash
   ./ghunt.sh analyze work/candidates.json --descriptions work/fb_descs.txt work/olx_descs.txt --city mumbai --out work
   ```
5. Optional: generate WhatsApp Web upload commands via `./ghunt.sh share-cmd work/mumbai-cuda-gpu-deals.md`.
