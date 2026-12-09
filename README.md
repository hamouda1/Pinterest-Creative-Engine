# Pinterest Creative Engine v0.2
AI art direction, free-form scene graph, offline Playwright rendering, AI visual review, bounded revisions and human-approved handoff. No production publishing or private catalog access.

## Offline setup
Python 3.11:
```sh
pip install -r requirements.txt
python -m playwright install chromium
python -m unittest discover -s tests -v
python -m creative_engine.demo
```
Synthetic previews are not evidence of actual product performance.

## Authorized live batch (local or private environment)
Set GEMINI_API_KEY in environment, optional GEMINI_MODEL (default verified gemini-3.8-flash). Never commit credentials, real product files, outputs or reports to this public repo. Confirm photo rights and provider data handling. Use separate Google project for quota isolation. Each variant costs 2 calls (design + review), up to 4 with one correction. Failed layout may consume only one call. No automatic API retries.
```sh
python -m creative_engine.produce batch --product examples/product.json --out out/batch --variants 3 --corrections 1 --max-calls 12 --allow-api
```
Use local authorized photos, verified facts, and rights_confirmed:true in each product JSON. Demo generates synthetic assets for example. Add multiple --product arguments to batch. Outputs: PNG, layout JSON, review receipts, usage summary. Completed variants resume by fingerprint and checksum. Output locking prevents concurrent local writers. A persistent SQLite daily request ceiling (default 24) is available via --daily-limit and --budget-db; reuse the same private DB across local runs. GitHub runners are ephemeral, so this is not a distributed quota guarantee. Request limit is not a monetary guarantee. Provider failure stops the batch.
## Human approval
Inspect actual PNG and source photos before export:
```sh
python -m creative_engine.produce approve --folder out/batch/FINGERPRINT/variant-1 --destination private/approved --product-id PRODUCT_ID --board-id BOARD_ID --reviewer REVIEWER --confirm-rights
```
AI-passed is not human-approved. Approval exports local PNG, layout, receipt, manifest; does not publish anything. CI only uses synthetic offline tests. See docs/PLAN.md for outstanding integration and live evaluation.

## Offline comparison
Use `python -m creative_engine.performance examples/experiment.csv` on matched organic test rows. This calculates descriptive CTR/lift and confidence intervals, not causality or revenue.

## Private production worker (v0.3)
Prepare a local manifest using examples/intake.example.json. Confirm image rights and verified facts, and use local authorized photos only. Run `python -m creative_engine.intake --manifest private/products.json --destination private/workspace/inputs`. Then run `python -m creative_engine.worker --workspace private/workspace --daily-limit 24 --stock-target 30 --max-calls 8 --allow-api`. The worker processes at most one product per invocation, saves checkpoints and pauses at quota/provider failure. One transient 5xx retry is counted against the limits; no 429 retry. Schedule the command on a trusted persistent machine only. No public real assets, no unattended GitHub-hosted private state, no publication. Stock is AI-reviewed candidate stock, not human-approved publishable stock; remove/export reviewed candidates using a documented private process. Existing publisher integration still requires a verified private asset transport and a separate opt-in adapter.

## Cloud deployment
An opt-in production workflow is available, disabled until configured with a separate private state repository and limited token. See [deployment instructions](docs/DEPLOYMENT.md). No existing publisher is modified.
