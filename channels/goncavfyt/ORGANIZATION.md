# Channel organization

`catalog.json` is the repeat-avoidance topic index and a small set of playlist references. It is not a production checkpoint or authoritative current release status. A video's `logs/state.json`, release evidence and the observed YouTube Studio row own that status.

## Categories and playlists

- `technology` → **Technology Explained** (`PLFtVyF6L_1e4`): technology and devices.
- `everyday-science` → **Everyday Science & Fun Facts** (`PLaddncJBPFQ8`): body, perception, nature and everyday curiosities.

Playlist membership evidence is in `analytics/reports/2026-10-25-151232/`. The public playlist inventory was checked then; use current Studio before relying on membership for a new upload.

## Topic and release records

The three dated plans contain the channel's approved multi-video topic sets and research products:

- `docs/week-2026-11-19-plan.md`: 19–25 November, 18:30 Europe/London.
- `docs/week-2026-11-19-second-plan.md`: 19–25 November, 12:30 Europe/London. The first 12:30 slot was missed; the ringing-ears Short was published later that evening. Its evidence records this exception.
- `docs/week-2026-11-26-third-plan.md`: 26 November–2 December, 12:30 and 18:30 Europe/London.

These times are release-calendar choices, not measured optimum hours: the available analytics did not include hourly audience activity. The topic index contains historical, completed and planned topics to prevent accidental repeats; check each workspace and Studio before treating a topic as unfinished or a release as current.

## Production ownership

- `PROJECT.md` is the channel workflow contract.
- `VISUAL_STYLE.md` and `frames/approved/F001.png`, `F019.png`, and `refs/doodle-cap-dude-full-body.jpg` are the identity/style authority. The recurring character is the canonical Stickman, never a realistic person.
- `.opencode/skills/goncavfyt-video/SKILL.md` routes agents to the contract; `.opencode/commands/novo.md` starts a new video.
- A unique `videos/<slug>/` workspace owns that video's script, manifest, candidates, selection reviews, voice, timings, approved frames, poster variants, render/QA and release evidence. `videos/why-knuckle-cracking-pops/` is the tracked script/config exemplar; the completed microwave workspace is read-only.
- `scripts/flow_batch.py` validates a completed four-JPEG Flow ZIP; `scripts/wait_download.ps1` moves one matching new ZIP into the channel inbox. Follow the currently installed Orca guide for browser interactions, then match the downloaded batch to its prompt before review.

## Reproducibility boundary

Git tracks the contracts, reusable scripts, approved reference art and dated topic/research plans. Generated candidates, voice files, final MP4s, account screenshots and Studio evidence remain in local per-video workspaces and are deliberately not published in the repository. A new agent can reproduce the workflow and topics from the tracked files, but must use the authorized Google Flow, ElevenLabs and YouTube Studio account for new media and release actions. Current release state must be verified from local evidence and Studio, never inferred from this bounded index.
