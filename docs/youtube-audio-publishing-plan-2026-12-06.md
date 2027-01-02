# YouTube publishing plan for Vietnamese and English sutta audio

Research date: 2026-12-06. Repository baseline: `162c13ece`. This document defines the rollout, starting with a local inventory and ending with a reconciled public catalog.

## YouTube Creative Commons setting — 2026-12-09

The editor's instruction to publish the recordings as Creative Commons applies to YouTube's `creativeCommon` platform setting for tracks that pass source and artwork rights checks. This platform setting does not replace upstream license terms or required source and artwork credits.

The uploader sets the license on insert, preserves it during visibility updates, and confirms it in the final API readback before removing the local MP4 and thumbnail. The status update preserves the existing embed, public-stats, audience, synthetic-content, and scheduled-publication fields. Human listening and spoken-content review remain pending.

As of Dec 9, all 100 public videos had a verified `creativeCommon` setting. Seventy-five were originally uploaded under YouTube Standard; four had already been migrated, and the remaining 71 were updated in three sequential metadata-only passes (25, 25, and 21). Each update preserved public visibility and the prior audience and synthetic-content settings. No media was reuploaded. The migration report is in ignored `audio/youtube/license-migration.json`.

## Rollout evidence — 2026-12-07

Fifty videos are public and reconciled. The text-only [publication index](youtube-audio-publication-index-2026-12.json) records each video and playlist URL, title, full description, sutta link, artwork/source basis, verification status, and pending listening review. Rebuild it from the local verified ledgers with `python3 scripts/youtube_publication_index.py`. The ignored `audio/youtube/progress.json` and per-track `upload.json` retain operational state; no media or credentials are in Git.

- On 2026-12-06, the editor instructed the project to publish all registered Vietnamese and English audio on YouTube. This authorizes the project action; it does not change upstream license declarations or constitute written permission from third-party rights holders.
- The OAuth client remains in Google Cloud Testing. The configured test account refreshed authorization successfully on 2026-12-07, and the API confirmed the intended channel.
- [SN 1.5](https://www.youtube.com/watch?v=qY_ipjGJEQk) uses the registered CC0 cover.
- [DN 1](https://www.youtube.com/watch?v=zx_vucsiJAE) uses the project title card because its registered cover is CC BY-SA. It is 1.79 hours long.
- [DN 4](https://www.youtube.com/watch?v=0ACsZAos1aU) uses its attributed CC BY cover.
- [MN 26 original](https://www.youtube.com/watch?v=B7AOl_PPWKg) uses its registered CC0 cover.
- The 50 videos comprise 48 DN recordings, MN 26 original, and SN 1.5 original. DN audience editions cover DN 1–10; standard Vietnamese editions cover DN 1–9; English editions cover DN 1–9. Playlists separate collection and version.
- YouTube reports processing complete, a custom thumbnail, one matching playlist item, and public video/playlist status for each. Real Chrome playback checks found the media element advancing with no player error for the first four videos; those checks used an autoplay test flag. A second anonymous Chrome check used default autoplay settings for DN 1 children, older-adult, and English: all three began paused, and clicking Play advanced media time with `muted: false`, `readyState: 4`, and no player error. These checks establish browser streaming only, not audible human review or spoken-content accuracy.
- A read-only reconciliation on 2026-12-07 checked all 50 remote videos, 7 playlists, 50 playlist items, and 12 distinct sutta routes. Titles, descriptions, audience flags, public visibility, playlist membership/order, thumbnail presence, and local render deletion all passed.
- A signed-out browser inspection of the SN 1.5 description found its canonical sutta URL as a clickable YouTube redirect to the exact reader route. The English-locale YouTube page also displayed “Auto-dubbed” and “Synopsis by Gemini” UI labels; those are platform UI, not text in the uploaded description or video. No dubbing or synopsis feature was enabled or authored by the project.
- Signed-out Chrome checks of DN 1 children (Made for Kids) and DN 1 English also found decoded clickable redirects to the exact DN 1 reader route; no video playback was needed for this link check.
- The channel-level automatic-dubbing setting remains unverified; no channel setting has been changed.
- The exact temporary MP4 and thumbnail were removed after final API readbacks for every completed video. Source MP3s and site audio registrations were not changed. Human audio review remains pending.
- The inventory audit found 3,763 video tracks whose registered cover is CC0, public domain, or CC BY. For the remaining 7,634 tracks, the renderer uses the project's original `youtube-title-card-v1` artwork instead of embedding a CC BY-SA or unasserted image. Counts are per video track; the same sutta cover can serve multiple editions.
- English video titles now prefer the project's `englishTitle` metadata. When no English title exists, the renderer uses the Pāli title and UID rather than inventing a translation.
- The YouTube 100-character limit is handled by truncating long titles at a word boundary with an ellipsis while preserving the UID and edition. Titles for the four public DN English videos were updated and API-read back after this rule was added.
- A provider-free metadata audit passed all 11,397 inventory tracks: no empty or over-limit titles, no over-limit descriptions/playlists, and no missing sutta links. It found 320 titles needing word-boundary ellipses, 3,642 English records using the documented Pāli-title fallback, and a maximum generated description length of 785 characters. Reproduce with `python3 scripts/youtube_metadata_audit.py`.

The 50 completed tracks include 41 Vietnamese readings (11 standard, 10 children's, 10 adult, and 10 older-adult) and 9 English readings: DN 48, MN 1, SN 1, AN 0, KN 0. This is 50 of 11,397 tracks; 11,347 remain. The initial rights assessment recorded English Sujato as `NOASSERTION` because it had not yet accounted for the root Bilara `LICENSE.md`; the 2026-12-08 pinned-source verification below supersedes that assessment. Human audio review remains pending.

The 25-video daily cap is reached for Pacific quota date 2026-12-07. The second batch, covering DN 5–10, uploaded sequentially and passed per-video API readback; all 25 local MP4s and thumbnails were removed after success. A timed start first failed on sandbox DNS during OAuth refresh, before any video insert; state checks showed no upload ID or per-track state, then the batch completed after network access was enabled. The runner counts completed uploads by Pacific date and rechecks the cap before each video.

The next quota-day batch is queued for 2026-12-08. It covers DN 10 original and English, then DN 11–15 editions: 25 tracks and 32 registered MP3 parts (970,401,120 bytes). All source parts were size/hash-verified, with only unavailable local parts fetched from the approved public R2 host; no TTS was generated. All 25 MP4s and thumbnails are pre-rendered and hash-verified; videos total 3,313,932,079 bytes under ignored `audio/youtube/renders/`. The render preflight passed 25/25 with zero failures. After each successful upload, the local MP4 and thumbnail are deleted only after the public video, playlist, and thumbnail readbacks pass.

- **Per-video publication, reaffirmed 2026-12-08:** after the Pacific quota opens, publish each planned key in order as soon as that key is ready. Do not wait for a whole cohort to render. `youtube_batch.py` calls `upload_one` for one key at a time; it renders that key only if its verified render is absent, publishes it, confirms the final video/playlist/thumbnail readbacks, removes the exact local MP4 and thumbnail, records progress, and then advances. If a key fails, stop on that key and preserve its local recovery state; earlier successes remain recorded. The 2026-12-08 live runner was already waiting under its original code, but its 25 renders are all ready, so that batch also uploads serially. The reset wrapper on disk now skips the batch-wide render preflight for future runs.

After each batch, reconcile live API state and regenerate the committed publication index:

```bash
python3 scripts/youtube_reconcile.py --client <desktop-client.json> \
  --channel UC6CbNyyPUk8qxAKAVaFVoQA --check-pages
python3 scripts/youtube_publication_index.py
```

## Rollout evidence — 2026-12-08

Seventy-five videos are public. The [publication index](youtube-audio-publication-index-2026-12.json) has been regenerated from the verified local ledger. A fresh read-only reconciliation passed for 75 videos, 7 playlists, 75 playlist items, and 17 sutta pages with no errors. Human audio-content review remains pending.

At that Dec 8 snapshot, 11,322 remaining tracks required at least 453 quota days at 25 videos per day (ignoring future OAuth interruptions, platform limits, and other failures). The 25/day cap remains until project quota usage can be read; the optional 50/day increase has not been validated.

- The third batch used the Pacific 2026-12-08 quota window and covered DN 10 original/English, all five editions for DN 11–14, and the three DN 15 audience editions. It published 20 Vietnamese and 5 English tracks, sequentially.
- Each video became public only after its final video, playlist, metadata, and thumbnail readbacks passed. Its exact local MP4 and thumbnail were deleted before the next key was processed. The full local audit passed for all 75 public tracks; 96 registered MP3 parts matched their video evidence.
- The initial 2026-12-09 queue contained DN 15 original/English, all five editions for DN 16–19, and DN 20 children/adults/older-adults. It had 25 tracks, 42 registered MP3 parts, and 1,434,560,640 registered source bytes. A temporary rights hold paused that queue. The pinned CC0 clarification below cleared it, and the resulting Dec 9 batch is recorded in the new rollout section.
- **Staged render storage snapshot, 2026-12-08 10:05 UTC:** 369 MP4/thumbnail pairs are present: 25 for the active queue and 344 ahead of it. They use 22,830,790,798 MP4 bytes plus 71,344,913 thumbnail bytes. A recursive audit matched all 738 files to their render hashes and source inventory; no publicly completed track retained a local MP4. Preserve these already staged files and remove each pair only after its own successful public API readback; do not extend the ahead-of-queue render set.
- Publishing is per video. `youtube_batch.py` renders the next item only if needed, uploads it, verifies the final public state, playlist and thumbnail, removes its local render, records progress, and then advances. Do not extend the ahead-of-queue video-render backlog: preserve existing staged files until their individual uploads succeed, and render later items immediately before their one-at-a-time upload. The reset wrapper no longer waits for a whole cohort render preflight on future runs. The already-running Dec 8 process retained its loaded version, but all 25 of its render assets had passed preflight before the quota opened.
- The reset helper is a one-batch waiter: after its planned quota day completes, it exits and does not prepare or schedule another day. After a successful batch, reconcile remote state, regenerate the publication index, build a fresh plan from current progress, then start the next one-batch waiter. If any track fails, inspect saved state before planning or resuming; do not auto-retry an ambiguous upload.
- A read-only Cloud Quotas check for `locuno-com` was attempted after these three clean 25-video days. It could not return usage: the Cloud Quotas API is disabled for the active gcloud consumer project, and the active gcloud identity lacks `serviceusage.services.use` on `locuno-com`. No API, IAM role, or quota was changed. Keep the 25/day cap until an authorized quota readback is available; this limits optional scale-up, not the scheduled publication run.
- **Pinned English license clarification, 2026-12-08:** the exact Bilara commit `11c9d708978cde8ba61096d8a75f7ddfb846f639` includes a root [`LICENSE.md`](https://github.com/suttacentral/bilara-data/blob/11c9d708978cde8ba61096d8a75f7ddfb846f639/LICENSE.md#L3) stating that Bilara translations supported by SuttaCentral are CC0-1.0. This global statement covers the published `translation/en/sujato` files, including `kn/ja`; `_publication.json` also has per-unit CC0 records for 12 of the 13 listed units. The source lock and YouTube rights gate now use this pinned evidence. This supersedes the earlier NOASSERTION hold for English Sujato; the translator and source remain credited as a courtesy and the source license is not the project's own CC0. SuttaCentral's separate request about AI-derived uses remains recorded apart from the license; the editor authorized Gemini accessibility narration and the user authorized YouTube publication. Human audio review remains pending.
- The refreshed 2026-12-09 plan has 25 tracks, 42 registered MP3 parts (1,434,560,640 source bytes), zero text-rights holds, and includes the English-standard versions under the pinned CC0 source license. All 25 tracks matched the existing render preflight; they were then published one at a time as described in the Dec 9 rollout below. The plan is recorded in ignored `audio/youtube/next-batch-plan.json`.

## Rollout evidence — 2026-12-09

One hundred videos are public and reconciled. The fourth 25-video quota-day batch ran sequentially on Dec 9, taking the ledger from 75 to 100. It covered DN 15 original and English; all five editions for DN 16–19; and DN 20 children's, adult, and older-adult editions. The batch published 20 Vietnamese and 5 English videos.

- Each video was processed and made public one at a time. The final API readback confirmed the channel, public visibility, successful processing, expected playlist item, title, description, thumbnail, and Creative Commons license before the local MP4 and thumbnail were removed. Source MP3s and listening review status were unchanged.
- A fresh API reconciliation passed for 100 videos, 7 playlists, 100 playlist items, and 22 distinct sutta pages, with no errors. It confirmed local render cleanup and exact video-to-playlist membership and order. See the ignored `audio/youtube/reconciliation.json` and per-track `upload.json` files.
- The text-only [publication index](youtube-audio-publication-index-2026-12.json) was regenerated from the reconciled ledger. It contains 100 published records and reports 11,297 remaining tracks.
- The rights-aware network-free audit covered all 11,397 inventory tracks and found 0 text-rights holds and 0 image holds. English source rights use the pinned Bilara CC0 evidence described above; they are not inferred from the editor's publication instruction.
- The next plan contains 25 tracks for Pacific quota date 2026-12-10, with reset at 2026-12-10 08:00 UTC. Keep the 25-video/day cap because project quota usage could not be read and a higher limit has not been validated. A guarded one-batch waiter is active and will recheck the date, rights, ledger, and cap at reset.
- At 25 videos per day, the 11,297 remaining tracks require at least 452 quota days, excluding future OAuth interruptions or other platform limits.
- Human audio-content review remains pending. API reconciliation proves metadata, processing, playlist placement, license state, and media cleanup; it does not prove spoken-content accuracy or human listening approval.

## Rollout evidence — 2026-12-10

One hundred twenty-five videos are public and reconciled. The fifth 25-video quota-day batch took the ledger from 100 to 125 and published 20 Vietnamese tracks and 5 English tracks in order: DN 20 standard and English; all five editions for DN 21–24; and DN 25 children's, adult, and older-adult editions.

- The index records 125 public videos, all with `creativeCommon`, successful processing, public playlist placement, verified thumbnails, and removed local renders. The local API reconciliation passed for 125 videos, 7 playlists, 125 playlist items, and 27 sutta pages with no errors.
- A fresh filesystem audit compared all 125 progress records with the reconciled index and found no local `video.mp4` or `thumbnail.jpg` in any published track folder. It did not remove or alter queued renders.
- Website PR [#2226](https://github.com/streamentry/kinh-tang-pali/pull/2226) merged at `6e50c2d8585b69db963fb249a85b91a6126b1d3a`; both exact-head CI runs passed. Matching Pages run [48570250799](https://github.com/streamentry/kinh-tang-pali/actions/runs/48570250799) succeeded. A live DN 1 page check found all five edition links.
- The next plan contains 25 tracks for Pacific quota date 2026-12-11, with reset at 2026-12-11 08:00 UTC and no text-rights holds. Keep the 25-video/day cap; a higher quota has not been verified.
- The reconciled index now has 11,272 tracks remaining. At 25 per quota day, that requires at least 451 days, excluding OAuth interruptions, platform limits, and other failures.
- PR #2232 reintroduced an older 100-record index on main while the channel had 150 reconciled public videos. This branch restores the 150-record index from the verified #2228 publication. No videos are reuploaded; verify the current Pages deployment after this repair merges.
- Human audio-content review remains pending. Technical upload, API readback, render cleanup, and website link checks do not establish human review of the spoken content.

## Rollout evidence — 2026-12-11

The public publication index now records **150 of 11,397** eligible tracks; **11,247 remain**. The fifth 25-video quota-day batch published sequentially and extended the previous 125-record index. It added DN 25 original and English-standard; all five editions for DN 26–29; and DN 30 children, adults, and older-adults.

- The index reconciliation passed for 150 videos, 7 playlists, 150 playlist items, and 32 sutta pages at 2026-12-11 08:51:47 UTC.
- Website PR [#2228](https://github.com/streamentry/kinh-tang-pali/pull/2228) merged at `8600507e335c6b35af85ce9d32de37360ed060f0`; both exact-head CI checks passed.
- The first Pages deployment attempts timed out while syncing files. Retrying the failed deploy job on current main succeeded in [run #2402](https://github.com/streamentry/kinh-tang-pali/actions/runs/48762056994). Live checks found the expected YouTube links on DN 25–30 pages, with no missing or unexpected video IDs.
- The public index records every new item as public with `local_render_removed: true`. A new filesystem scan for this batch has not been performed; confirm per-track records and local files when shell access is available.
- The last prepared schedule pointed to the next Pacific quota reset at 2026-12-12 08:00 UTC (15:00 ICT). The next-batch plan and operational ledger are local-only and not on main; read their current values before acting.
- The publisher PIDs and singleton lock are unverified. A shell inspection previously failed automatic approval because the workspace was out of credits. Do not infer that the process stopped, do not start a second uploader, and do not bypass approval.
- Human audio-content review remains pending. Technical publication checks do not establish human listening approval.

See the [Dec 12 publishing handoff](youtube-audio-publishing-handoff-2026-12-12.md) for the next-agent prompt and operating checklist.

## Rollout evidence — 2027-01-01

The publication ledger now contains **225 of 11,397** eligible videos, leaving **11,172**. The Jan 1 Pacific quota batch published 25 videos sequentially, from MN 6 through MN 11. The batch included the original and English-standard editions where present and the three audience editions for MN 7–11.

- The final API reconciliation passed for 225 videos, 11 playlists, 225 playlist items, and 47 sutta pages with no errors.
- For all 25 additions, YouTube confirmed public visibility, successful processing, the expected playlist, title, description, thumbnail, and Creative Commons license. Each YouTube description contained the canonical URL for its matching sutta. After readback, the local MP4 and thumbnail were removed. The source MP3s and site registrations were unchanged.
- The rights-aware inventory reported no text-rights holds for the batch. Human listening and spoken-content review remain pending.
- Website index PR [#2264](https://github.com/streamentry/kinh-tang-pali/pull/2264) merged at `5a80c1acd2dc1c2db36b7ec58922b42b34dc4745`; both CI checks passed. Pages run [#53118710401](https://github.com/streamentry/kinh-tang-pali/actions/runs/53118710401) succeeded. The signed-out check at 2027-01-01 09:53:59 UTC found all 25 new YouTube links on the six matching sutta pages, with none missing. Combined with the 25 YouTube description readbacks above, the links work in both directions. The local verification report is `audio/youtube/site-links-2264.json`.
- A second signed-out audit at 2027-01-01 15:48 UTC fetched all 47 distinct sutta pages in the current 225-record publication index and parsed their YouTube anchor links. It matched all 225 expected video IDs, with no failed routes or missing links. The audited index SHA-256 was `50bdf4cf32ad1a8304bbbc652f0df6ba231ac7daae35257d20563f2497647145`; the detailed result is in ignored local `audio/youtube/site-links-225-full-audit-20270101.json`.
- The next plan contains 25 tracks for Pacific quota date 2027-01-02, resetting at 08:00 UTC (15:00 ICT), beginning with MN 11 original. At the 25-video daily cap, 11,172 remaining tracks require at least 447 quota days, excluding interruptions and other platform limits.

## Readiness checkpoint — 2027-01-02

The pre-reset publication ledger still records **225 of 11,397** eligible videos as public; **11,172 remain**. This is a readiness snapshot, not evidence that the Jan 2 batch has started.

- A read-only API and website reconciliation passed for 225 videos, 11 playlists, 225 playlist items, and 47 sutta pages, with zero errors. It confirmed the existing public metadata, playlist placement, sutta links, thumbnails, and local-render cleanup records.
- The Desktop OAuth client is the ignored repository-root file `apps.googleusercontent.com.json`, mode `0600`. A live refresh and `channels.list(mine=true)` check in this session returned the configured channel `UC6CbNyyPUk8qxAKAVaFVoQA`. Pass this client with the absolute `--client` path. Stop before any video insert if refresh or channel verification fails.
- The network-free rights audit covered all 11,397 tracks: 3,763 registered covers, 7,634 project title cards, zero image holds, and zero text-rights holds. The provider-free metadata audit covered all 11,397 tracks with zero issues; the longest generated title was 100 characters and the longest description was 785 characters. Both audit reports are ignored local files.
- The next plan contains 25 tracks for Pacific quota date 2027-01-02 and begins with `mn/mn11/original`. All 25 MP4 and thumbnail pairs match their saved render-manifest hashes; none has an upload record or is already in the publication ledger. The publisher processes each track sequentially and removes only that track's MP4 and thumbnail after its final public video, playlist, and thumbnail readbacks pass.
- A fresh `ffprobe` pass over all 25 queued MP4s found H.264 Constrained Baseline at 1920×1080, `yuvj420p` with `color_range=pc` and `color_space=bt470bg`, plus AAC mono at 48 kHz. All audio and container durations matched the saved render manifests. This is full-range 4:2:0, not the exact limited-range `yuv420p` named in the pilot plan. YouTube's published settings call for H.264, 4:2:0 chroma, and 48 kHz audio; these outputs match those entries, though the encoder profile is Baseline rather than the recommended High profile. A 2-second temporary conversion probed as limited-range `yuv420p`/BT.709; no queued media was changed. Any encoding-profile migration must be a separate reviewed rendering change with image/playback QA, preserve the original audio, and replace pending videos only after the new outputs pass checks. [YouTube encoding guidance](https://support.google.com/youtube/answer/1722171)
- A filesystem scan found no MP4 or thumbnail left for any of the 225 public tracks. It found 219 pending MP4/thumbnail pairs (9,564,967,853 MP4 bytes) for unpublished tracks; keep them until their own successful readbacks. Do not remove a pending render to claim storage savings.
- At 2027-01-02 02:54 UTC, the scheduled publisher was enabled for 15:05 ICT (08:05 UTC), five minutes after quota reset. No run was recorded yet and scheduler delivery was reported as unknown. Treat this as a scheduled start, not a live publisher. Before any manual start, inspect actual run/session handles, the singleton lock, and per-track upload state to avoid a duplicate.
- Human listening and spoken-content review remain pending. The technical checks above do not establish either.

## Website cross-links — 2026-12-08

The /audio/ page links to the English and Vietnamese Internet Archive collections. Each\nsutta page links to published YouTube editions from the newest date-stamped index in\ndocs/, and only when the index has a complete successful API reconciliation and the\nrecord confirms public visibility, successful processing, and a verified thumbnail. The\nVietnamese Archive.org description already links to the project site. The English item\ndescription still needs that backlink; its page reports an active derive task, so edit it\nonly after that task clears and an Archive.org account is connected.

## 1. Scope and channel structure

Publish one landscape video for each registered audio version of each sutta across DN, MN, SN, AN and KN. Use the existing MP3s unchanged as inputs. Combine the registered parts of a long reading into one continuous video unless a verified YouTube limit requires splitting it. Preserve every part, in order, and use the same sutta URL on every resulting video. Preserve the website's existing audio and listening review status.

| Local export | Logical tracks | MP3 files and parts | Hours |
| --- | ---: | ---: | ---: |
| Vietnamese | 6,695 | 6,854 | 533.75 |
| English | 4,702 | 4,759 | 212.43 |
| Total | 11,397 | 11,613 | 746.18 |

These are measured snapshots from the ordered USB manifests under `audio/usb-export/`. The Vietnamese count includes 6,137 standard readings and 558 DN/MN audience versions. The English count excludes 1,435 catalog texts without eligible English prose, all in KN. The longest combined readings in these exports are about 6 h 6 min in Vietnamese and 2 h 41 min in English. Refresh the inventory against the current repository before production.

Use one project channel initially. Organize it into Vietnamese and English sections with collection playlists and separate DN/MN Vietnamese playlists for children, adults and older adults. This gives 16 base playlists. Add focused group playlists for long collections using the pinned [navigation tree](navigation.md) and reuse the same video IDs. Prioritize useful entry points such as SN 22, AN by book and KN by work. Use collection or group catalog order, including range UIDs and gaps in English KN. If a top-level playlist grows unwieldy or hits a platform limit, shard by traditional group and link to the group playlists from the collection description or channel section. Avoid one giant bilingual playlist.

| Playlist example | What belongs there |
| --- | --- |
| Trường Bộ (DN) · Kinh văn Việt 2026 | Vietnamese standard DN recordings |
| Trung Bộ (MN) · Diễn giải cho người lớn tuổi | Vietnamese MN older adult versions |
| Tương Ưng Bộ (SN) · Kinh văn Việt 2026 | Vietnamese standard SN recordings |
| Majjhima Nikāya · English Audio | English MN recordings |
| Khuddaka Nikāya · Available English Audio | The 916 eligible KN recordings in the snapshot |

## 2. Build the inventory and rights record

Create a network-free inventory from the catalog and current registrations in `content/audio/` and `content/audio/en/`. Reuse the website's audio resolver and eligibility rules so stale sidecars, unpublished audience versions and missing English prose are surfaced explicitly. Compare the exact UID and version set with the USB manifests. For each part, verify byte count and SHA-256 against its registration, including multipart tracks whose top-level hash describes the assembly. If a cache file is missing, recover the exact registered object using its existing R2 URL and verify it before rendering. Record exclusions, duplicates and blocked assets with reasons.

Join `(collection, uid)` to [the sutta cover registry](../source/sutta-covers.json). It has 6,137 entries, of which 4,194 carry a CC BY-SA variant. It records local file, image hash, credit, source, license and composition notes. Use a matching CC0, public-domain, or CC BY cover with attribution. For CC BY-SA or unasserted covers, use the project's original `youtube-title-card-v1` artwork instead; do not embed the unresolved cover in the video. Record the actual artwork hash and treatment for every render. The title card is drawn by the renderer, carries the repository's MIT code attribution, and makes no claim that it depicts a historical scene. The separate [visual assets registry](../source/visual-assets.json) marks the Minh Tuệ painting as `NOASSERTION`; never use it without a separate rights basis.

Maintain a YouTube-specific source rights record for both languages. Check Vietnamese project text, audience prose and any third-party material actually narrated. For English, resolve provenance per track. Credit Bhikkhu Sujato as translator where his text is used, SuttaCentral/Bilara as its source, and the Kinh Tạng Pāli project for its published English fills and audio edition. The [English release decision](editorial-decisions-2026-11-29-english-audio-release.md) covers the existing R2 destination. Its [source rights packet](audio-english-approval-packet-20261127.md) records the pinned source map and SuttaCentral's separate AI-use request; its 2026-12-08 addendum documents the exact pinned CC0 license evidence. Record the basis for redistribution on YouTube before sending the affected media, including private uploads. Potentially eligible project-only tracks may proceed through their own rights checks. Use the YouTube license setting supported by the rights record for the actual video. [YouTube Terms](https://www.youtube.com/t/terms) · [YouTube license options](https://support.google.com/youtube/answer/2797468)

## 3. Render from MP3 and repository images

1. Build an FFmpeg renderer with one deterministic template per language, with clear edition labels and a consistent visual hierarchy. Use the matching cleared cover or documented fallback, the verified title and UID, and a compact credit treatment. Check letter spacing, Vietnamese diacritics, Pāli diacritics, contrast and title truncation on a phone and TV. An illustrative image should never be captioned as a historical photograph of a scene from the sutta.
2. Start narration immediately. Keep the MP3 sequence, original pauses and pace. Decode multipart assets in registered order and join the decoded audio on a continuous timeline without inserting extra gaps. Encode the delivery audio once, with no music, voice regeneration, or speech-based edits.
3. Pilot 1920×1080, 16:9, 24 or 30 fps, H.264 progressive, yuv420p, MP4 fast start, AAC-LC at 48 kHz. Start with 128 kb/s for mono speech. Use quality-based video encoding and measure real output sizes and processing time. Keep a matching JPEG thumbnail with a readable title and edition label. [YouTube encoding guidance](https://support.google.com/youtube/answer/1722171) · [Thumbnail API](https://developers.google.com/youtube/data/reference/rest/v3/thumbnails/set)
4. Probe the MP4 for channel layout, duration, stream types and dimensions. Test start, middle, end and multipart seams on pilot renders. Validate timestamps from registered part durations or measured section boundaries. For manual YouTube chapters use `00:00`, at least three ascending entries and segments of at least ten seconds. Provide captions when source text and verified timing are available. Do not invent timing or assume platform-generated captions are accurate. [YouTube chapters](https://support.google.com/youtube/answer/9884579)
5. Render to an approved scratch volume with a measured free-space floor and a small rolling buffer. The source exports already take 53.73 GB of MP3 payload. At an illustrative combined bitrate of 1 Mb/s, retaining all videos would take about 336 GB before overhead. Measure the pilot and extrapolate by collection. Keep original inputs, reproducible render recipes and audit records. Free verified temporary outputs in batches after YouTube processes them. Keep all media outside Git.

## 4. Titles, descriptions and links

Derive titles from the current published text and metadata. Use a verified English title for English videos. If one is unavailable, use the published Pāli title plus UID and an English edition label. Keep the sutta title and UID prominent, and distinguish audience explanations in both title and thumbnail. Use `vi` or `en` in the video's language and audio language fields as supported by the API. Check the selected category against the channel's available categories. Validate title and description against API limits, including UTF-8 byte length. [Video resource fields](https://developers.google.com/youtube/data/reference/rest/v3/videos)

| Edition | Title template |
| --- | --- |
| Vietnamese standard | `{Vietnamese title} ({UID}) · Kinh văn Việt 2026` |
| Vietnamese children | `{Vietnamese title} ({UID}) · Diễn giải cho trẻ em` |
| Vietnamese adults | `{Vietnamese title} ({UID}) · Diễn giải cho người trưởng thành` |
| Vietnamese older adults | `{Vietnamese title} ({UID}) · Diễn giải cho người lớn tuổi` |
| English | `{English title} ({UID}) · English Audio` |

Example English description structure:

> Listen to the English translation of {title} ({UID}), from the {collection name}.
>
> Read and compare the sutta: https://streamentry.github.io/kinh-tang-pali/sutta/sn/sn13.9/
>
> Continue listening: {matching playlist URL}
>
> {Verified translator, source and project credits for this recording.}
>
> Narration generated with Gemini text-to-speech.
>
> Image: {work} by {author}, {source URL}, {license URL}. {Changes, if any.}

Use the project site's route builder and catalog UID for every URL. Verify the public response, canonical URL and page identity for every distinct sutta during implementation, with a cached result for versions sharing that page. The example route above follows the repository's [reader route](../src/pages/sutta/%5Bcollection%5D/%5Buid%5D.astro) and [site configuration](../astro.config.mjs). Live verification of the example was unavailable in the research tool. Put the canonical sutta URL near the top of the description. Enable the channel's advanced features and test the actual link on YouTube desktop and mobile. [YouTube external links](https://support.google.com/youtube/answer/13748639)

Keep descriptions specific to the text, using a published synopsis if one exists and clearly labeling the edition being read. Use a few relevant search terms and spelling variants. Measure YouTube Search impressions, CTR, watch time and playlist continuation. If the site already has appropriate analytics, track visits from YouTube separately. The backlink is chiefly a reading and source verification path. Base discoverability work on accurate titles, descriptions and useful playback. [How YouTube Search works](https://support.google.com/youtube/answer/16090438)

## 5. Upload through the YouTube Data API

- Use channel owner OAuth 2.0. Configure scopes from the endpoints used for uploads, video updates and playlists. Store tokens in a protected local credential store. Verify `channels.list(mine=true)` returns the configured channel ID before any write. Confirm the channel can upload long videos and use custom thumbnails and clickable description links. [API authorization](https://developers.google.com/youtube/data/guides/authentication)
- Define an explicit audience decision per edition. The children's explanations are intentionally directed at children and should be treated as made for kids unless the channel owner documents a different classification supported by YouTube's criteria. Verify `selfDeclaredMadeForKids` and the effective audience. Describe the synthetic narration in every description and use `status.containsSyntheticMedia` for realistic synthetic content as applicable. Save the write response and verify the viewer label or Studio setting in the pilot. Google documents that `videos.list` does not return the synthetic disclosure field. [Audience guidance](https://support.google.com/youtube/answer/9528076) · [Synthetic content disclosure](https://support.google.com/youtube/answer/14328491) · [Video status fields](https://developers.google.com/youtube/data/reference/rest/v3/videos#status.containsSyntheticMedia)
- Give each edition one durable identity keyed by channel, collection, UID, language and version. Track audio, cover, render and metadata hashes separately so description fixes can update the existing video. Keep a local SQLite ledger with request intent, resumable session and byte offset, video ID, processing status, playlist item IDs, visibility, failures and verification times. Keep session URLs and OAuth tokens out of routine logs.
- Use `videos.insert` in private mode with subscriber notifications disabled for bulk backfill. Resume a failed transfer using the same session and server offset. On an unknown completion, reconcile against the channel's uploads playlist and an item code in the video's metadata before initiating a new upload. If still ambiguous, quarantine the job for Studio review. Reconcile playlist inserts by video ID and playlist ID before retrying. Retry transient network, rate and server errors with bounded backoff. Stop for quota, revoked credentials, wrong channel, claims or policy errors. [Resumable uploads](https://developers.google.com/youtube/data/guides/using_resumable_upload_protocol) · [Playlist insertion](https://developers.google.com/youtube/data/reference/rest/v3/playlistItems/insert)
- After processing, apply thumbnails, captions where available and playlist membership in catalog order. Read back what the API exposes, verify Studio copyright checks and public playback, and schedule or promote the approved batch. A failed metadata operation should resume that operation using the stored ID. For a published mistake, make that video private while repairing it. Require explicit operator action to delete or replace a published video.

### Capacity

Google's current default is 100 `videos.insert` calls/day, plus 10,000 units/day for other methods. `thumbnails.set`, `playlistItems.insert`, and `videos.update` each cost 50 units, so the current private-then-public workflow uses about 150 write units per track plus read calls. Start at 25 videos/day (about 3,750 write units plus reads); 11,397 tracks take at least 456 days at that rate. A later increase to 50/day would use about 7,500 write units plus reads and take at least 228 days, if the actual project and channel limits allow it. Check Cloud quota usage before increasing. [Quota calculator](https://developers.google.com/youtube/data/determine_quota_cost) · [Audits and quota](https://developers.google.com/youtube/data/guides/quota_and_compliance_audits) · [API revision history](https://developers.google.com/youtube/data/revision_history) · [Channel upload limits](https://support.google.com/youtube/answer/10383400) · [Long video limits](https://support.google.com/youtube/answer/71673)

Google's OAuth documentation says refresh tokens issued to an External app in Testing expire after seven days for scopes beyond basic profile access. This project uses the YouTube write scope. Read-only refreshes using the existing test-user token succeeded on 2026-12-08 at 09:50 UTC and again on 2026-12-10; `channels.list(mine=true)` confirmed the configured channel on both checks. The Desktop OAuth client JSON is now at `/Volumes/SSD/kinh-tang-pali/apps.googleusercontent.com.json`, mode `0600` and ignored by Git. On 2027-01-01, `python3 scripts/youtube_auth.py --client /Volumes/SSD/kinh-tang-pali/apps.googleusercontent.com.json` refreshed the existing authorization successfully and `channels.list(mine=true)` returned the configured channel `UC6CbNyyPUk8qxAKAVaFVoQA`. `youtube_batch.py` passes its `--client` value to each upload; `youtube_upload.py` refreshes authorization and checks the channel before writes. Do not print credentials or substitute another identity. Stop before any video insert if refresh or channel verification fails. [OAuth token lifetime](https://developers.google.com/identity/protocols/oauth2)

**OAuth continuity check, 2027-01-01:** the ignored `audio/youtube/oauth-token.json` has no recorded expiry or issue-time field. Its saved client ID and channel match the current Desktop client and configured channel, and a refresh-token value is present. The live refresh and channel check succeeded on Jan 1. This proves only that refresh worked at that time; it does not guarantee the next refresh or establish the refresh token's issue date. The earlier filesystem-mtime estimate from 2026-12-10 is superseded by this server response. At each upload, keep the normal refresh and channel check; if either fails, stop before `videos.insert`, preserve renders and require successful authorization before resuming. Do not change Cloud Console status or scopes automatically.

Google also documents Personal mode for a single-account app. It avoids the Testing-mode seven-day refresh-token expiry, but requires a new Personal-mode project/client; an existing External project cannot be converted, and only the Google Account that creates the Personal-mode project can authorize it. See [Personal mode setup](https://support.google.com/cloud/answer/15544987) and [app audience settings](https://support.google.com/cloud/answer/15549945?hl=en). Consider this only if that account controls the target YouTube channel; after any approved reauthorization, verify `channels.list(mine=true)` matches the configured channel before resuming uploads. No new project, client, or Cloud setting has been changed.

## 6. Rollout and finish criteria

| Phase | Work | Evidence to advance |
| --- | --- | --- |
| Inventory | Freeze source and target channel config. Produce the manifest, rights queue, URL audit and proposed playlist order. | All current registrations accounted for, exact part identities, deterministic filenames and titles, documented rights holds. |
| Private pilot | Pick roughly 12 rights-cleared examples covering both languages, all five collections where eligible, all four Vietnamese versions, multipart, short and long readings, and a range UID. | Every pilot renders, processes, plays and seeks correctly. A simulated interrupted transfer and playlist write reconcile without duplicates. Check mobile readability, credits, disclosure and audience settings. |
| Public pilot | Release a small batch and test it signed out. | Every pilot video lands on its own correct sutta, both languages are easy to find, playlist positions match the manifest, and each approved visibility change is confirmed. Review Studio for claims or restrictions. |
| Scale | Start at 10–25 uploads/day if channel limits allow. Stage by collection and edition with a rolling render buffer. Increase only after multiple clean batches and observed stable processing. | Pause on a claim, a wrong link or audio track, repeated unexplained processing failures, or a playlist mismatch. Fix the root cause before the next batch. |
| Close | Compare the complete manifest with YouTube video and playlist readbacks. | Every eligible and cleared edition has the intended public video, working sutta link, correct playlist position and recorded technical verification. List held items separately and keep the all-audio objective open while any in-scope track remains held. Human listening stays pending until someone actually reviews the recording. |

At this scale the main downside is a channel filled with interchangeable uploads. Test whether a listener can find an exact sutta, choose the intended edition, follow the source link, and continue listening in order. Use meaningful images and clear edition labels. Avoid repeated promotional comments, duplicate videos and misleading metadata. Treat this as an accessibility library and budget for zero monetization revenue. YouTube's spam rules and Partner Program standards are separate. [Spam policy](https://support.google.com/youtube/answer/2801973) · [Monetization policies](https://support.google.com/youtube/answer/1311392)
