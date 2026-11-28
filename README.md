# ai-reels-shorts-pipeline

Makes short vertical AI explainer videos (Reels / Shorts, 1080x1920, about 10 s) with no agent in the loop:

topic spec -> **live source check** -> render (typed hook, silence-then-rise daf-only audio, break, drop, items) -> `manifest.json` + video file.

Each video gets its own look (palette, background, font) and sound (groove, pitch, tempo). `pipeline/looks.py` never reuses a look that is already in `manifest.json`.

## What is NOT in this repo
No audio samples, no fonts, no keys, no tokens. `scripts/fetch_assets.py` downloads them at run time:
- Drum samples: VCSL Frame Drum, CC0 1.0 (github.com/sgossner/VCSL).
- Fonts: Lexend, Manrope, Sora, Outfit, Rubik, Figtree, Poppins from github.com/google/fonts (SIL OFL).
Secrets live only in GitHub Actions secrets.

## Run it
Actions -> **Produce reels** -> Run workflow (count = how many videos). It also runs every 6 hours. Output: artifact `videos` (30 days) and `manifest.json` committed to the repo.
Locally: `pip install numpy pillow && python scripts/fetch_assets.py && python -m pipeline.make` (needs ffmpeg).

## Topics and the fact gate
`topics/queue.json` holds specs. Every spec names a source page and `must_contain` quotes. `pipeline/sourcecheck.py` fetches the page live and fails the video if a quote is missing or a number in the video text is not on the page. Nothing renders without passing.

`pipeline/draft.py` can write new specs with the ai-provider-router (free-tier providers, keys as secrets). It only proposes; the same gate decides. Needs: GROQ_API_KEY, AI_ROUTER_GEMINI_KEYS_JSON, AI_ROUTER_HF_KEYS_JSON, AI_ROUTER_OPENROUTER_KEYS_JSON, NVIDIA_API_KEY (any one is enough).

## Status
Rendering and the source gate are tested. Drafting with the router and publishing are not. Publishing (Zernio for Facebook) is not wired yet.

## Open-source parts fetched at run time (nothing licensed is committed)
| What | Licence | Used for |
| --- | --- | --- |
| VCSL Frame Drum samples (sgossner/VCSL) | CC0 1.0 | all audio |
| Google Fonts (Lexend, Manrope, Sora, Outfit, Rubik, Figtree, Poppins) | SIL OFL 1.1 | on-screen text |
| Lucide icons (lucide-icons/lucide) | ISC | scene icons (rendered with CairoSVG) |
| CairoSVG (pip) | LGPL-3.0, used as a library, not bundled | SVG to PNG |
| NumPy, Pillow (pip) | BSD / HPND | frames and audio |
| ffmpeg (apt) | LGPL/GPL, used as a program | encoding |

## Template kinds
steps, cards, flow, loop, bars, chips, compare, bubbles, bignum. `python tests/kinds.py` renders all of them to `tests/kinds.png`.
