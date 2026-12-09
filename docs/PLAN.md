# Implementation roadmap / status
T01: foundation, 7 original offline tests and 3 synthetic previews verified in run 48429543405.
T02: first real Gemini 3.8 Flash layout rendered successfully (run 48430225206). V0.2 implements independent visual review, bounded correction, and usage counters; live reviewer test and quota verification required.
T03: batch producer, rights gate, semantic angles, duplicate composition detection, cache, local receipts implemented. Real pilot: 10 authorized pantry products x 3 designs; human inspection and cost measurement required.
T04: offline matched-pair CTR/lift calculator implemented; controlled experiment not executed. Match product, link, intent and comparable exposure, randomize timing, measure organic outbound CTR and Amazon qualified orders; do not equate AI review scores with sales.
T05: local human-approved manifest export and checksum verification implemented. Private storage and actual publishing integration not enabled. No production changes without separate validation.
T06: per-invocation request ceiling, no automatic provider retries, stop on provider failure, offline CI and resumable completed variants implemented. Persistent local SQLite request ceiling and output locking implemented; distributed quota, shared storage, stock floor and monitoring require deployment.
Public repo: only generic code and synthetic assets. Real product data and outputs remain local/private, never in public CI artifacts. No automatic Pinterest publication. Human approval required.
