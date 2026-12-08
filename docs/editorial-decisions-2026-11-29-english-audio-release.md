# Editor decision: public release of English accessibility audio

**Decision date:** 2026-11-29
**Decision owner:** Project editor
**Scope:** The current 4,702 UID resolved-English candidate set at Bilara commit `11c9d708978cde8ba61096d8a75f7ddfb846f639`, identified by the source map SHA-256 `df9c9ee7aa3ceac4fc56cb3a309cb856f43b350446f1f54db2cf7e92da993ea4` and UID/source-hash map SHA-256 `52b22a04bbaf2fd95ac00f5aeb38b15e0ab1fc8650913879d1657c787f26d153`.

## Decisions

The editor approves the Iapetus voice and pace for the pinned profile `en-iapetus-gemini38-v1`, SHA-256 `d081a6960a825d56ceb44b8ae06d3db3116e451a2a76ffd3dd9c8cb37f1f4e3e`. The approved sample is `dn/dn1`, WAV SHA-256 `b9aba898f9c013579388f7e9d1c6911bc812fc7b41cd9b72cb8aeaa4972dec30`. The editor's feedback was: “the voice is perfect.” This approves voice and pace only; it does not approve spoken content.

The editor approves public R2 distribution for this pinned source scope, to the existing `kinh-tang-pali-audio` bucket at `https://pub-8fa53f5182904685bd0c13d6c894a0e9.r2.dev`, using immutable keys under `en/`. Release one batch after each 50 completed UID tracks: verify object hash, byte count, and range reads; then commit only registration metadata, create a PR, and merge its exact head without waiting for green CI. The final smaller batch may be released only after all eligible tracks have finished local generation. Do not use an admin bypass or merge a changed head. Do not commit audio or caches.

The editor approves the **$400 TTS-only** ceiling for Gemini input and audio generation, including sample and retry charges. R2 storage and request charges are outside that cap. The editor authorized those R2 charges at the account's standard rates; no separate numeric R2 ceiling was specified. Estimate and record gross storage and request costs for each batch before uploading. Rates and account free-tier usage can change; do not assume the account's current usage or free-tier balance.

## Rights record and limits

The pinned SuttaCentral English edition remains third-party material with `NOASSERTION`. The project records SuttaCentral's request against AI-derived use in the pinned source-rights decision packet. The editor chooses to proceed with this accessibility use and public audio distribution for the exact scope above. That is an internal editorial decision about the project's use; it is **not** written permission from SuttaCentral or a translator, legal advice, or a claim that the source license grants rights for TTS or distribution. Do not alter source license declarations or attribution and do not contact rights holders as part of this decision.

The track must read the current resolved English column exactly: pinned Sujato prose where present, otherwise only a published project English fill. Preserve segment order and provenance. Do not translate, fill gaps, summarize, explain, or paraphrase in this task. Do not use ASR. Keep every track's `review_status: pending` until a person listens and approves the spoken content.

The scope hashes above are pinned to the current candidate set, not future source changes. Run the provider-free preflight again before production or release if the source commit or store changes.

## License evidence update — 2026-12-08

The earlier `NOASSERTION` statement is superseded for the pinned Sujato English edition. The exact Bilara commit `11c9d708978cde8ba61096d8a75f7ddfb846f639` contains [`LICENSE.md`](https://github.com/suttacentral/bilara-data/blob/11c9d708978cde8ba61096d8a75f7ddfb846f639/LICENSE.md#L3), which dedicates all Bilara translations supported by SuttaCentral to CC0-1.0. The pinned `translation/en/sujato` files are in that published snapshot. `_publication.json` supplies CC0 records for 12 source units; the root licence statement covers `kn/ja`, which has no separate publication record.

This source CC0 remains separate from the project's own CC0. SuttaCentral's AI-use request is also separate from its licence terms. The editor's later Gemini TTS authorization and the user's YouTube publication instruction are the project decisions for this accessibility use. This correction does not change R2 destination or cost approvals. Human listening remains pending.
