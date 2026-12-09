# Pinterest Creative Engine

Independent experimental design engine. AI plans a free-form layout; deterministic code renders original, authorized product images. No Pinterest publishing, scheduler, private catalog access or production credentials.

## Quick start
Python 3.11:
```sh
pip install -r requirements.txt
python -m playwright install chromium
python -m unittest discover -s tests -v
python -m creative_engine.demo
```
The demo renders three hand-authored example layout specifications using synthetic assets, not AI-generated designs or real products. Output: `out/demo/`.

## Optional Gemini test (not enabled in CI)
Use a separate Google Cloud project if quota isolation is required. Set GEMINI_API_KEY in the environment (never commit it). Optional GEMINI_MODEL defaults to gemini-3.8-flash; verify model access and billing/quota in AI Studio. Prepare a local product JSON (see examples/product.json) and licensed local raster images. Explicitly authorize a single call:
```sh
python -m creative_engine.cli --product examples/product.json --output out/live.png --allow-api
```
First run the demo to create examples' synthetic image files in out/demo/assets. Product JSON resolves asset paths relative to its own directory. No retries, no automatic fallback, no scheduled API calls. AI output is validated and rendered as data, never executed as code. Do not use real private data in public CI or artifacts. Review all outputs before publishing.

## Status
P0: independent renderer, layout contract, offline fixtures/tests, opt-in Gemini adapter.
P1: real multimodal trial with explicit authorization, visual reviewer and bounded correction.
P2: 10 authorized pantry products, 3 concepts each, human review and measured cost.
P3: controlled performance experiment, private approved-asset handoff; production integration only after approval.
See docs/PLAN.md.
