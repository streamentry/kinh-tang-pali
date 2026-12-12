# YouTube audio publishing handoff — 2026-12-12

This note gives the next agent a verified handoff for the long-running YouTube publication goal. Keep the full goal active until all 11,397 eligible tracks are published and the web links are live.

## Verified progress

- The last successful API reconciliation after the Dec 11 batch passed at 2026-12-11 08:51:47 UTC: 150 videos, 7 playlists, 150 playlist items, and 32 sutta pages; 11,247 tracks remained. The later merge of PR #2232 reintroduced a stale 100-record index on main. PR #2229 is being updated to restore the reconciled 150-record index; verify both main and Pages after the repair merges.
- PR [#2228](https://github.com/streamentry/kinh-tang-pali/pull/2228), “Update YouTube publication index (150 videos),” merged as `8600507e335c6b35af85ce9d32de37360ed060f0`. Its two `validate-and-build` checks passed.
- The 25 additions over the previous 125 were: DN25 original and English-standard; all five editions for DN26–DN29; and DN30 children, adults, and older-adults. The index records every new item as public with `local_render_removed: true`.
- GitHub Pages run [#2402](https://github.com/streamentry/kinh-tang-pali/actions/runs/48762056994) ultimately succeeded after the initial deploy timed out while syncing files. A live read of DN25–DN30 confirmed the pages’ YouTube video IDs match the index: five each on DN25–DN29 and three on DN30, with no missing or unexpected IDs.
- Human listening/content review remains **pending**. Technical upload, API readback, and page checks do not count as human listening approval.

## Next upload window and current uncertainty

The prepared 25-per-Pacific-day schedule points to the next quota reset at **2026-12-12 08:00 UTC (15:00 ICT)**. The YouTube API documentation says daily quota resets at midnight Pacific: <https://developers.google.com/youtube/data/determine_quota_cost>.

The current local `next-batch-plan.json`, progress ledger, active publisher processes, and locks are not visible on `main`. PR #2229 is the current handoff and publication-index repair PR. Its branch is being updated to current main; recheck the exact head, refreshed CI, and Pages deployment before merge. The last direct process check was on 2026-12-10 and showed the one-shot publisher, continuation runner, and index watcher alive. Later publication of batch 126–150 proves the pipeline advanced, but their current process state is unknown. An automatic approval review for a read-only shell inspection failed because the workspace was out of credits; that command did not run. Do not bypass the review or infer that a process stopped. Do not start a second uploader until actual PIDs and the singleton lock are checked.

The shared checkout was last observed dirty on `seo/search-names`, with YouTube work and unrelated SEO changes. Preserve it: do not reset, clean, switch branches, or stage unrelated files. The existing plan has local edits not reflected in `main`; inspect the actual worktree before editing or committing.

## Copy/paste goal prompt for the next agent

> Continue the YouTube audio publishing plan at `docs/youtube-audio-publishing-plan-2026-12-06.md` until all 11,397 eligible Vietnamese and English audio tracks have their intended public YouTube videos and working links on the correct sutta pages. Do not stop at the current 150-video milestone.
>
> The user wants each completed video published promptly, one at a time. Keep uploads strictly serial. Preserve the current 25-video Pacific quota-day cap unless the user explicitly changes it. Use the registered audio and rights-cleared repository artwork or the approved project title card; do not regenerate audio, alter existing audio, or commit MP4/thumbnail media to Git.
>
> For each track, preserve its exact title, language, audience setting, Creative Commons license, disclosure, description, sutta URL, playlist, artwork provenance, and existing audio identity. Never upload a duplicate: reconcile an ambiguous insert using its stored upload state and YouTube API readback before retrying. Keep all source MP3s. Delete only that track’s local MP4 and thumbnail after processing succeeds and readback verifies the public video, correct metadata, thumbnail, and playlist item. Record the cleanup result.
>
> Begin by reading this plan and checking the live public index. Then inspect the actual local progress ledger, next-batch plan, active PIDs, and singleton lock before any restart. The last known direct process check is stale; do not restart from stale notes or an observation timeout. A previous shell check was not executed because automatic approval review failed with a workspace-credit error. Do not bypass approval; if access remains unavailable, leave the publisher untouched and report the blocker.
>
> After each completed batch, reconcile every video/playlist item, update the text-only publication index, create a PR, require green checks on its exact head, merge, and verify Pages plus the live sutta-page links. If Pages times out while syncing, check whether deployment is still active before retrying; the 150-video deployment succeeded on retry in run #2402. Preserve original video IDs and prior batches. Keep human listening status pending until a person actually listens. Continue the full inventory through the final reconciliation; do not call any phase or partial batch complete.

## Source links

- Current public index: <https://github.com/streamentry/kinh-tang-pali/blob/main/docs/youtube-audio-publication-index-2026-12.json>
- Plan: <https://github.com/streamentry/kinh-tang-pali/blob/main/docs/youtube-audio-publishing-plan-2026-12-06.md>
- PR #2228: <https://github.com/streamentry/kinh-tang-pali/pull/2228>
- Successful Pages run #2402: <https://github.com/streamentry/kinh-tang-pali/actions/runs/48762056994>
- Verified live pages: [DN25](https://streamentry.github.io/kinh-tang-pali/sutta/dn/dn25/), [DN26](https://streamentry.github.io/kinh-tang-pali/sutta/dn/dn26/), [DN27](https://streamentry.github.io/kinh-tang-pali/sutta/dn/dn27/), [DN28](https://streamentry.github.io/kinh-tang-pali/sutta/dn/dn28/), [DN29](https://streamentry.github.io/kinh-tang-pali/sutta/dn/dn29/), [DN30](https://streamentry.github.io/kinh-tang-pali/sutta/dn/dn30/)
