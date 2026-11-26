# Channel organization

`catalog.json` is a small index for the two approved primary categories, YouTube identities, per-video workspaces/checkpoints, and dated report links. It is not the source of production state: each video's `logs/state.json` and related production records own that state. Validated, dated analytics reports own metric observations; preserve them rather than rewriting history.

## Categories and playlists

- `technology` → **Technology Explained**: technology and devices, including the microwave-door explainer.
- `everyday-science` → **Everyday Science & Fun Facts**: body, perception, nature, space, and everyday curiosities.

Each video gets one primary category. The two approved playlists were absent from the Studio inventory, so only these two public playlists were created:

| Category | Playlist | ID | Public URL | Verified membership |
| --- | --- | --- | --- | --- |
| `technology` | Technology Explained | `PLFtVyF6L_1e4` | https://www.youtube.com/playlist?list=PLFtVyF6L_1e4 | Why Can You See Through a Microwave Door? (`-MMHApG2I70`) |
| `everyday-science` | Everyday Science & Fun Facts | `PLaddncJBPFQ8` | https://www.youtube.com/playlist?list=PLaddncJBPFQ8 | Why Mars Has Blue Sunsets (`Q-704fzEpkA`); The Doorway Glitch That Deletes Your Thoughts (`s24__GIp2jU`) |

Membership and public status were verified in Studio. Orca displayed the Technology public playlist with its video. The Everyday Science public URL returned its correct title, but the final page capture was blank and Orca reported `runtime_unavailable`; rely on the saved Studio membership evidence for its contents, not the incomplete public capture. Evidence is under `analytics/reports/2026-10-25-151232/` and linked from `catalog.json`.

Brain Freeze (`5w2AF9_49Bo`) remained `Programado` for 27 Oct. 2026, and Voice Sounds (`JY6-xmqu4e0`) remained `Programado` for 25 Oct. 2026; neither was added. No video was published or had its visibility, schedule, title, or content changed as part of playlist organization.

## Ownership and `/novo`

Production checkpoints, assets, and release evidence stay in their existing video workspaces. The catalog links to them but does not rewrite or replace them. `/novo` consults the catalog to avoid repeating a known topic; analytics proposals do not automatically change topic selection, prompts, or production rules. `/analise` adds only validated links to immutable dated reports.

## Inventory coverage and gaps

The index covers the four locally tracked video workspaces (Mars blue sunsets, recorded voice, brain freeze, and water-wrinkled fingers) plus two channel-only records (the completed microwave reference and the observed doorway video). This is a bounded working inventory, not a claim to enumerate all historical channel content. The doorway ID and playlist membership were verified in the Studio session; its saved evidence is linked in `catalog.json`.

Catalog `youtube_status` values use the canonical ASCII set `public`, `scheduled`, `draft`, `private`, `unlisted`, and `unknown`. The original localized Studio labels remain unchanged in the dated source evidence; in this capture, `Público` maps to `public` and `Programado` maps to `scheduled`.

The dated Studio inventory recorded Brain Freeze as `scheduled` (Studio label `Programado`) for 2026-10-27 and Voice Sounds as `scheduled` (Studio label `Programado`) for 2026-10-25. The three public Shorts listed above were confirmed as `public` (Studio label `Público`). Fingers remains `unknown` with no YouTube ID; historical delivery records remain linked without being treated as current status. Unknown inventory fields are not negative findings.

## Analytics snapshot

The bounded 27 Sep.–24 Oct. 2026 Shorts report is `analytics/reports/2026-10-25-151232/report.md`; its validated immutable data is in `metrics.json`. It covers three public Shorts. Per-video engaged views, retention, APV and other detailed metrics were not available from the captured UI and remain null, not zero. No experiment or `/novo` adaptation was proposed or applied.
