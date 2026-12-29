# Release notes

One entry per deployed version, newest first. The version and date come from `version.json`
(`python bump_version.py` before every push). Entries before 1.0.25 were filled in afterwards from the
git history.

## 1.0.35 — 2026-12-29

- Fix: on `/admin/general-videos`, reloading the page during an upload left the card empty, and a new try was refused
  ("… is still being processed") while the first upload was still being shrunk on the server. A reloaded page now
  shows the running upload on its card with its progress and shows the video when it is done; a new upload for the
  same entry while one runs says so clearly and follows the earlier one. No database changes.

## 1.0.34 — 2026-12-29

- New admin page **General videos** (`/admin/general-videos`, linked from every admin menu): record or upload videos
  that are not forecasts, each with a **tag** (the name the code finds it by), a **shape** (square 720×720, 9:16
  720×1280 or 16:9 1280×720) and a text shown under the video. One video per tag + shape. Stored in R2 under
  `general/` (`video-<id>-<shape>.mp4` + `.jpg` poster). The code loads them with `general_video(tag)` /
  `general_videos(tag)`, also from templates.
- The admin recorder can now record in 9:16 and 16:9 as well as square (preview, background, branding and framing
  guide follow the shape). The forecast pages still record square.
- `/lp/moon`: the intro video is the general video tagged `lp-moon-intro` when there is one (9:16 on phones, 16:9 or
  square on computers), with its text under it; otherwise the built-in intro file as before.
- Hebrew place search for places abroad through **LocationIQ** (only for queries with Hebrew letters, tried before
  Photon; "Search by LocationIQ.com" credit under the list). Off until `LOCATIONIQ_API_KEY` is set: without it,
  search works exactly as in 1.0.33.
- **Database:** new table `tbl_general_videos`. Run `docs/sql/2026-12-29_general_videos.sql` in the Supabase SQL
  editor. Until then the General videos page says the table is missing, and `/lp/moon` plays its built-in intro.

## 1.0.33 — 2026-12-29

- Fix: place search still failed on the live site in 1.0.32. Both free geocoders refuse the server (Nominatim answers
  HTTP 629, Photon does not connect from Render), so the **visitor's browser** now asks Photon directly
  (`static/places.js`, on every page with a place field), with the server's `/geocode` / `/reverse-geocode` as a
  fallback. Same results, Hebrew included. No database changes.

## 1.0.32 — 2026-12-29

- Fix: place search failed on the live site ("Expecting value: line 2 column 1"). Nominatim blocks the server and
  forbids search-as-you-type, so `/geocode` and `/reverse-geocode` now use **Photon** (photon.komoot.io,
  OpenStreetMap data): places only, no duplicate names. Nominatim is kept as a fallback; if both fail the list stays
  closed and the server logs the geocoder's reply.
- **Hebrew place search**: a query in Hebrew finds Israeli places and shows them in Hebrew (e.g. "הרצ" →
  "הרצליה, מחוז תל אביב, ישראל"). Places abroad are still found only by their English names. Place boxes and lists
  follow the typing direction; the hint says "English or עברית". No database changes.

## 1.0.31 — 2026-12-29

- New **Progressed Sun** page (`/progressed-sun`, button on the main page): the secondary-progressed
  (day-for-a-year) Sun's sign and degree, the dates that degree runs from and to (about a year), and its forecast
  text and video, by sign + whole degree (`/forecast/progressed-sun`).
- New admin page `/admin/progressed-sun-forecasts` (same as the Secondary one: edit texts, upload / record /
  delete videos in R2 under `progressed_sun/`), linked from every admin menu.
- Database: new tables `tbl_progressed_sun_forecasts` (360 sign + degree rows) and
  `tbl_progressed_sun_forecasts_texts` (27 texts: cardinal 1–9, fixed 10–18, mutable 19–27), created by
  `docs/sql/2026-12-29_progressed_sun_forecasts.sql` (already run). The texts are Hebrew placeholders until
  the real ones are written on the admin page.

## 1.0.30 — 2026-12-28

- Fix: recorded videos with **Sound clean-up** on failed to upload ("ffmpeg failed: Failed to inject frame into
  filter network: Invalid argument"). The clean-up chain (`moon_video.CLEAN_AUDIO`) now ends with a fixed
  mono/stereo channel layout, which the server's old ffmpeg 4.4 needed.
- The server now uses the recent ffmpeg bundled with `imageio-ffmpeg` before the system ffmpeg on PATH
  (`moon_video.find_ffmpeg`). No database changes.

## 1.0.29 — 2026-12-24

- Admin recorder, **Background**: None (default), Blur the room, Image (five painted examples or your own image,
  kept in the browser) or Green screen (green / blue cloth, tolerance). Blur and Image cut the person out in the
  browser with MediaPipe's selfie segmenter (`static/admin/vendor/mediapipe/`, about 14 MB, loaded on first use).
- **Branding** drawn into the video, each part on/off: logo (on by default, the site's crescent or your own;
  corner + size), site address, title for the first seconds.
- With a background or branding on, the take is recorded from a 720×720 canvas (`static/admin/recorder-fx.js`):
  the preview is what is saved. Everything off records the camera directly, as before.
- **Trim** start / end before uploading, **Sound clean-up** (noise reduction, even loudness; ffmpeg on the
  server), **mic level meter** with a "no sound" warning, **framing guide**, laptop **keys** (Space, ↑ ↓, P),
  **Download** the take.
- Server: the finish routes take `trim_start`, `trim_end` and `clean_audio` for recordings
  (`moon_video.compress`). No database changes.

## 1.0.28 — 2026-12-24

- **Record video** on every card of all four admin forecast pages (Moon, Tertiary I, Tertiary II, Secondary):
  films a square video with the laptop or phone camera (front camera first, switch to back), up to 3 minutes,
  with a 3-2-1 countdown, play back, **Accept and upload** or **Retake**, and a **Mute** option. The accepted
  take goes through the same shrink + R2 upload as a file.
- **Teleprompter** over the top of the preview with the card's text (editable for that take only, never saved):
  scrolls with the recording, tap to pause / resume, speed (also while recording), text size and reading line,
  remembered in the browser. The text is not in the video.
- Recordings are cut to the centre square shown in the preview (`moon_video.compress(fit="crop")`); uploaded
  files still get black bars. "Discard recording?" before closing or leaving with a take not accepted.
- New files `static/admin/recorder.js` and `static/admin/recorder.css`. No database changes.
- Added `RELEASE_NOTES.md` and `TODO.md`, and their rules in `CLAUDE.md`.

## 1.0.27 — 2026-12-24

- New admin pages **`/admin/tertiary2-forecasts`** (36 texts, one per sign + decan, grouped by sign) and
  **`/admin/secondary-forecasts`** (27 texts, grouped Cardinal / Fixed / Mutable). Same abilities as Tertiary I:
  edit and save each text, upload or delete a square video per text, "last updated" labels.
- Secondary text 6 (used by cardinal signs and by mutable signs at 0°) is shown under Cardinal with a **Mixed** tag.
- Tertiary II videos are shown on the main page under the Tertiary II forecast, Secondary videos on the
  Secondary Progression page under its forecast. Stored in R2 under `tertiary2/` and `secondary/`.
- The three text admin pages now share one template (`admin_text_forecasts.html`) and one set of routes
  (`TEXT_TECHNIQUES` in `app.py`). All admin menus link to all three.
- Database: `updated_at` added to `tbl_tertiary2_forecasts_texts` and `tbl_secondary_progression_forecasts_texts`
  (`docs/sql/2026-12-24_tertiary2_secondary_texts_updated_at.sql`).

## 1.0.26 — 2026-12-24

- Tertiary I admin page: each text takes a full row (video on the left, text box across the rest).
- Data fix (no code): 15 Tertiary I texts stored HTML codes (`&quot;`, `&#39;`); replaced with the real
  characters. The main page looks the same.

## 1.0.25 — 2026-12-24

- New admin page **`/admin/tertiary1-forecasts`**: one card per text (29), grouped Cardinal / Fixed / Mutable,
  with the signs and degrees that use it and a sign + degree finder. Edit and save each text; upload or delete
  a square video per text (stored in R2 as `tertiary1/text-NN-square.mp4`).
- Main page: a Tertiary I result whose text has a video shows it under the forecast.
- Video upload chunk and status routes are shared by the admin pages (`/admin/video/...`); one video is processed
  at a time across pages.
- Database: `updated_at` added to `tbl_tertiary1_forecasts_texts`
  (`docs/sql/2026-12-24_tertiary1_texts_updated_at.sql`).

## 1.0.24 — 2026-12-22

- Admin Moon forecasts: delete a video version from R2; last-updated labels for videos and texts.

## 1.0.23 — 2026-12-22

- Admin: upload a square Moon of Transit video, compressed on the server and stored in Cloudflare R2.

## 1.0.22 — 2026-12-06

- `prepare_moon_videos.py`: print UTF-8 so it does not crash on the Windows console.

## 1.0.21 — 2026-12-06

- Admin page for Moon of Transit forecasts: video + editable text per house + group.

## 1.0.20 — 2026-12-03

- Mobile landing page: square forecast video, no scroll jump, intro video size in Safari.

## 1.0.19 — 2026-12-03

- Own domain astrooutlook.com: default `SITE_URL`, og:image from `SITE_URL`, docs for the Brevo-authenticated sender.

## 1.0.18 — 2026-12-01

- Per-house Moon of Transit videos; double opt-in for landing page subscribers.

## 1.0.17 — 2026-11-19

- Subscribers admin page, unsubscribe logging, personal e-mail link, keep the Sun sign.

## 1.0.16 — 2026-11-19

- Welcome e-mail right after landing page sign-up.

## 1.0.15 — 2026-11-18

- Forecast update e-mails to landing page subscribers, with one-click unsubscribe.

## 1.0.14 — 2026-11-18

- Landing page: forecast without an e-mail gate, optional sign-up, remember the visitor, store the Sun sign.

## 1.0.13 — 2026-11-10

- Landing page: new submit button text and ready message; admin login trims env values; Hebrew app summary
  and architecture PDFs.

## 1.0.12 — 2026-11-09

- Scheduled Moon of Transit test e-mails via Brevo; admin page for recipients and the send log.

## 1.0.11 — 2026-11-05

- Google Analytics 4 on all pages, with calculation and lead events.

## 1.0.10 — 2026-11-02

- Landing page: larger link preview image.

## 1.0.9 — 2026-11-02

- Landing page: marketing consent, privacy notice and Meta Pixel.

## 1.0.8 — 2026-10-31

- Save landing page e-mails; share one database connection pool.

## 1.0.7 — 2026-10-31

- Landing page: pre-fill the date of birth 30 years back; add the Render deploy skill.

## 1.0.6 — 2026-10-22

- Landing page: no vertical scroll, tap-to-play intro with sound, calendar picker.

## 1.0.5 — 2026-10-22

- Link the landing page from the main page.

## 1.0.4 — 2026-10-22

- Hebrew Moon of Transit landing page for ad campaigns.

## 1.0.3 — 2026-10-22

- Media files and project logic documentation.

## 1.0.2 — 2026-10-21

- Site favicon.

## 1.0.1 — 2026-10-13

- Version and release date-time shown on the main page.
