# Doodle Cap Dude video production

This folder contains the `goncavfyt` YouTube Shorts workflow. Start from the repository root and use `/novo` for a new Short or the `goncavfyt-video` skill to resume one. Before production, read `PROJECT.md`, `VISUAL_STYLE.md` and the selected video's checkpoint. `PROJECT.md` is the production contract; this README is only the map.

## Source of truth

- `PROJECT.md`: research, viewer-first script, visual, voice, render and release gates.
- `VISUAL_STYLE.md` plus `frames/approved/F001.png`, `F019.png` and `refs/doodle-cap-dude-full-body.jpg`: canonical Stickman and drawing style.
- `catalog.json` and `ORGANIZATION.md`: repeat-avoidance topic index and playlist references. Per-video `logs/state.json` and Studio evidence are the release-status source of truth.
- `docs/week-2026-11-19-plan.md`, `week-2026-11-19-second-plan.md` and `week-2026-11-26-third-plan.md`: approved topic choices, research products and release experiments. Check each video's workspace for its actual checkpoint.
- `.opencode/skills/goncavfyt-video/SKILL.md`: agent entry point, also loaded by `.opencode/commands/novo.md`.

## New video workspace

Create a unique `videos/<slug>/` folder. Use `videos/why-knuckle-cracking-pops/` as the tracked technical template: copy its `config.yaml` and `scripts/`, set the new `project_id`, and keep every configured path relative to the new workspace. Do not use the legacy channel-root `config.yaml` or the read-only microwave project as a new video's output workspace.

Each workspace owns its script and research products, exact narration text, manifest, visual prompts, candidate images and review records, Kai audio/timings/captions, approved full-bleed frames, visual-approval record, poster variants, one final MP4, QA report and `logs/state.json` checkpoint. Keep candidate and generated media out of Git; commit reusable workflow, contracts and compact topic plans instead.

## Local tools

- Python 3.12; install the Python packages used by the tracked scripts in the active environment: PyYAML and Pillow for config/rendering, plus faster-whisper and its audio dependencies for word alignment. `voice_align.py` also contains optional legacy TTS code; new channel narration uses the authorized Kai browser workflow.
- FFmpeg and ffprobe with libass, available on `PATH` or through `tools/fetch_ffmpeg.py`.
- Orca CLI with the signed-in Google Flow, ElevenLabs and YouTube Studio browser profile. Load the version-matched `orca-cli` guide; complete login/2FA/CAPTCHA manually. Never buy credits or bypass access controls.

## Reusable script loop

Run commands from the selected video workspace unless a command explicitly takes a channel-relative path:

1. Research three candidate topics from reliable sources and record the lived worry, tell-a-friend sentence, plain-word list, twist, boundary and CTA in `video_script.md`. Apply the script completion criterion in `PROJECT.md`.
2. Plan contiguous narration spans and visual microbeats in `manifest/video.json` and `visual_prompts.md`. Reuse the generic hook/CTA only for those beats; use the accepted topic-specific F002 Stickman image as the primary thumbnail background.
3. Generate four independent Flow candidates for each new image. Capture an offset-aware `StartedAt` before downloading; route the resulting ZIP through `scripts/wait_download.ps1`, then validate/extract with the channel `scripts/flow_batch.py` helper. Match the new batch to its prompt before selection. Inspect all four actual images and record review evidence; technical decode is not visual acceptance.
4. Generate the exact narration with Kai using the authorized ElevenLabs browser session. Keep the provider name out of public metadata and do not claim commercial voice rights. Align from the workspace with `python scripts/voice_align.py --audio narration/voice.mp3`.
5. Prepare approved frames and `logs/visual_approval.json`, run workspace tests, then render to an absent absolute output path with `python scripts/render.py --out <absolute-path-to-workspace/render/final.mp4>`. Require QA for sync, H.264/AAC, 1080x1920, 30 fps and zero black frames.
6. Typeset three topic-specific 9:16 poster options on the shared banner base: white panel, thick black outline, large uppercase Impact text, safe margins and a simple topic accent. The primary uses the accepted topic frame, never the generic hook.
7. Leave a Draft by default. Schedule or publish only with explicit authorization for that named scope; record the observed Studio state, video ID, release time and screenshot/JSON evidence. Never publish immediately under scheduling authorization.

The caption builder groups real word timestamps into short 1–3-word cues by default. Preserve this behavior and the render duration cap in the tracked scripts. Re-run the workspace tests after script changes.

## Release status and disk discipline

`catalog.json` records known topics to avoid repetition; it is not a substitute for checking Studio. For current state, use the specific video's checkpoint and `logs/youtube-*.json` evidence, then reconcile with YouTube Studio when needed. The week plans state whether a release time is measured or an inference; the current analytics have no hourly audience data.

Keep the four candidates and necessary QA/release evidence for each produced frame. Avoid duplicate snapshots, contact sheets, render samples and exports unless needed for a specific review. Keep one final MP4 per workspace. Do not delete user files or historical releases without authorization.
