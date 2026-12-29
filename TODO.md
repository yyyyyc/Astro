# TODOs

The steps of every change, newest first. Each change gets a heading with its date and title, and a checklist
that is ticked off as the work is done. Steps left open are still to do (for Claude or for you; steps for
you are marked **(you)**).

## 2026-12-29 — Fix: general video upload lost after reloading the page (released in 1.0.35)

A reload during an upload left the card empty, and a new try was refused ("… is still being processed") while the
first upload was still being shrunk on the server.

- [x] `active_video_job`: the admin page gets the running job of each entry and follows it after a reload
- [x] A new upload for the same entry while one runs: clear message, and the page follows the earlier job
- [x] Test (reload during shrinking, second tab, the busy message)
- [x] Update `docs/PROJECT_LOGIC.md` (English + Hebrew)
- [x] Release (bump version, release notes, push) — after the upload running on the live site had finished
      (a deploy restarts the server and would stop it)

## 2026-12-29 — General videos (admin records / uploads, code loads them by tag) (released in 1.0.34)

Decisions: details in a new table `tbl_general_videos` · shapes square (720×720), 9:16 (720×1280), 16:9 (1280×720) ·
one video per tag + shape (a page picks the shape for the screen) · the caption is shown under the video · files in R2
under `general/` as `video-<id>-<shape>.mp4/.jpg` (by id, so a tag can be renamed) · first user: the `/lp/moon` intro
(tag `lp-moon-intro`; without it the built-in intro file is used).

- [x] SQL file `docs/sql/2026-12-29_general_videos.sql` + `docs/database-schema.md`
- [x] `moon_video.py`: 16:9 shape (`landscape`), `general/` file names
- [x] Recorder (`static/admin/recorder*.js/.css`): record in any of the 3 shapes
- [x] `app.py`: `/admin/general-videos` (add, edit, upload, record, delete) on the existing upload jobs; `general_video(tag)`
- [x] `templates/admin_general_videos.html` + "General videos" in every admin menu
- [x] `/lp/moon`: intro video by tag `lp-moon-intro`, caption under it
- [x] Test locally (admin page, upload in all 3 shapes, recorder shapes, landing page with and without the tag) —
      against a throwaway PostgreSQL (PGlite) with R2 replaced by a local folder; the live database and bucket were not touched
- [x] Update `docs/PROJECT_LOGIC.md` (English + Hebrew)
- [x] **(you)** Run `docs/sql/2026-12-29_general_videos.sql` in the Supabase SQL editor
- [x] Release (bump version, release notes, push)

## 2026-12-29 — Hebrew search for places abroad (LocationIQ) (code released in 1.0.34, off until the key is set)

Decisions: LocationIQ free plan (5,000/day, 2/s) · only for queries with Hebrew letters · the key stays on the server
(`LOCATIONIQ_API_KEY`; the free plan cannot restrict a key to the site) · "Search by LocationIQ.com" under the list
when it supplied the results (free plan rule) · without the key, everything works as before.

- [x] Server: `locationiq_places` (autocomplete, `accept-language=he`, places only) + `/geocode?source=locationiq`
- [x] Browser (`static/places.js`): Hebrew queries try LocationIQ first, then Photon; credit link under the list
- [x] Test in headless Chrome with a faked LocationIQ reply (with and without a key)
- [x] Update `docs/PROJECT_LOGIC.md` (English + Hebrew)
- [ ] **(you)** Create a LocationIQ account and an access token
- [ ] **(you)** Put the token in the local `.env` as `LOCATIONIQ_API_KEY` (for a real test) and in Render's Environment
- [ ] Test with the real token: are the names in Hebrew? (`he` is not in LocationIQ's documented language list)
- [x] Release (bump version, release notes, push) — 1.0.34, before the key was set

## 2026-12-29 — Fix 2: place search from the browser (released in 1.0.33)

1.0.32 still failed on the live site: Render's logs show Nominatim answering HTTP 629 (blocked) and Photon not
connecting at all from Render. Photon allows browser calls (`Access-Control-Allow-Origin: *`).

- [x] `static/places.js`: the browser asks Photon directly (search + current location name), falling back to the
      server's `/geocode` / `/reverse-geocode`; used on the 4 public pages and `/admin/recipients`
- [x] Test in headless Chrome on every page (Hebrew + English, choosing a place sets the timezone), and in Node
- [x] Update `docs/PROJECT_LOGIC.md` (English + Hebrew)
- [x] Release (bump version, release notes, push), then test place search on the live site

## 2026-12-29 — Fix: place search fails on the live site + Hebrew search (released in 1.0.32)

Cause: `/geocode` called Nominatim, which answered the server (Render) with an HTML page instead of JSON
("Expecting value: line 2 column 1"). Nominatim's free service forbids autocomplete and blocks shared hosting IPs.

- [x] Switch `/geocode` and `/reverse-geocode` to Photon (places only, no duplicates); Nominatim as fallback
- [x] Clear 503 message and a log line with the geocoder's status when both fail
- [x] Test locally: search, reverse lookup, fallback with Photon unreachable
- [x] Hebrew search: Hebrew queries get local (Hebrew) names for Israeli places; place boxes and lists `dir="auto"`,
      hint "English or עברית" on every place field
- [x] Test locally (הרצ, תל אביב, כפר סבא, באר שבע; English unchanged; Hebrew fallback)
- [x] Update `docs/PROJECT_LOGIC.md` (English + Hebrew)
- [x] Release (bump version, release notes, push)
- [ ] **(you)** Type a place (English and Hebrew) on the live site

## 2026-12-29 — Progressed Sun forecast page (released in 1.0.31)

Decisions: new tables like Secondary (sign + degree → text) · texts by the progressed Sun's sign and degree ·
3 groups (cardinal / fixed / mutable) × 9 texts = 27 texts, forecast_id = (group − 1) × 9 + text number ·
Hebrew placeholder texts until the real ones are written · admin page with videos from the start.

- [x] SQL file `docs/sql/2026-12-29_progressed_sun_forecasts.sql`: 2 tables, 27 placeholder texts, 360 rows
- [x] Calculation: progressed Sun (day-for-a-year), sharing the Secondary code
- [x] `/progressed-sun` page + `/progressed-sun/calculate` + `/forecast/progressed-sun`
- [x] Link from the main page; admin page `/admin/progressed-sun-forecasts` + admin menus
- [x] Test locally (calculation, mapping against the table, page, admin): SQL run and rolled back on Supabase,
      360 rows match the lists, degree dates checked one day either side, admin page + Save work
- [x] Update `docs/database-schema.md` and `docs/PROJECT_LOGIC.md` (English + Hebrew)
- [x] **(you)** Run `docs/sql/2026-12-29_progressed_sun_forecasts.sql` in the Supabase SQL editor (before deploying)
- [x] Release (bump version, release notes, push)
- [ ] **(you)** Write the 27 texts on `/admin/progressed-sun-forecasts`

## 2026-12-28 — Fix: recorded videos fail to upload when Sound clean-up is on (released in 1.0.30)

Cause: the server's ffmpeg (4.4) cannot choose a channel layout at the end of `CLEAN_AUDIO`
("Failed to inject frame into filter network: Invalid argument"). Uploaded files skip the clean-up, so they worked.

- [x] Reproduce with the failing recording on ffmpeg 4.4 (Ubuntu 22.04, in Docker)
- [x] Add `aformat=channel_layouts=mono|stereo` at the end of `CLEAN_AUDIO`; tested on ffmpeg 4.4 and 7.0
- [x] Prefer the bundled imageio-ffmpeg (recent) over the server's system ffmpeg (`moon_video.find_ffmpeg`)
- [x] Update `docs/PROJECT_LOGIC.md` (English + Hebrew)
- [x] Release (bump version, release notes, push)
- [ ] **(you)** Record a take with Sound clean-up on and upload it

## 2026-12-24 — Recorder: backgrounds, branding and enhancements (release A released in 1.0.29)

Decisions: background = **None** (default and fallback), **Blur**, **Image** (upload your own + a few built-in
examples), **Green screen** (real green cloth, clean key) · every enhancement has its own on/off switch, remembered
in the browser · branding: logo on by default, logo and texts replaceable, each element on/off.

How: with a background or branding on, the recorder draws the camera into a 720×720 canvas
(`static/admin/recorder-fx.js`: centre square, background, branding) and records `canvas.captureStream()` +
the microphone with `MediaRecorder`. What you see in the preview is what is saved; the teleprompter, framing guide
and mic meter stay page-only. Person cut-out: MediaPipe selfie segmenter, files in `static/admin/vendor/mediapipe/`
(no outside CDN). With everything off (or no canvas recording in the browser) it records the camera directly, as
in 1.0.28.

- [x] **(you)** Answer: background types, default, green screen, which enhancements, branding
- [x] **(you)** Answer the open questions: captions = both, chosen per take (teleprompter timing, free, by
      default; speech-to-text API for exact words) · vertical 9:16 = download only, not saved to the site ·
      3 releases (below) · branding on recordings only, uploaded files saved as they are
- [ ] **(you)** Before release C: an API key for speech-to-text in Render (e.g. `OPENAI_API_KEY`), only needed
      for exact captions

Release order: **A** backgrounds, branding, 1–6 · **B** 8–12 · **C** 13–16. Real-device test after each.

Release A:
- [x] Canvas pipeline + fallback to the direct recording if the canvas cannot be recorded / the cut-out cannot run
- [x] Background: None / Blur (strength) / Image (upload, remembered in the browser) / Green screen (green or blue,
      tolerance, spill taken off); five painted examples (night sky, moon glow, violet, dawn, zodiac wheel)
- [x] Edge softness setting; slow devices: cut-out every other frame, green key at 480 px, switch the cut-out to
      the processor if the graphics path is slow
- [x] 1 Trim start / end on the review screen (server cuts while shrinking, `trim_start` / `trim_end`)
- [x] 2 Sound clean-up (rumble filter, noise reduction, -16 LUFS, ffmpeg `CLEAN_AUDIO`) — on/off, default on
- [x] 3 Mic level meter + "No sound from the microphone" after 4 s of silence
- [x] 4 Framing guide (face oval, eye line, thirds) — on/off
- [x] 5 Laptop keys: Space record / stop, ↑ ↓ text speed, P pause the text, Esc close
- [x] 6 Download the take to the device
- [x] 7 Branding: logo (default on, the site's crescent logo, replaceable; corner + size), site address (text),
      title for the first 2–15 s (prefilled, this take only); each on/off
- [x] Server: finish routes take trim / clean-up (recordings only)
- [x] Automated tests in headless Chrome, desktop + phone size (fake camera with a person photo and with a green
      screen; real chunk/finish/status routes + ffmpeg; R2 replaced by a local folder): 30/30 each, and the
      1.0.28 recorder test still 21/21
- [x] Docs (PROJECT_LOGIC 2.7 item 8, EN + HE; admin page descriptions)
- [x] Release notes, version bump, commit, push (released in 1.0.29)
- [ ] **(you)** Test release A on real devices (steps below)

Release B:
- [ ] 8 Brightness / warmth sliders (live)
- [ ] 9 Keep several takes, pick the one to upload
- [ ] 10 Pause / resume within a take
- [ ] 11 Keep the take in the browser (IndexedDB) until the upload succeeds
- [ ] 12 Choose the poster frame

Release C:
- [ ] 13 Vertical 9:16 recording (720×1280), download only
- [ ] 14 Burned-in Hebrew captions (teleprompter timing or speech-to-text, editable before saving)
- [ ] 15 Background music under the voice (your own track, volume, fade) — on/off
- [ ] 16 Teleprompter follows the voice (Chrome only, experimental) — on/off

Test steps for release A (laptop, then iPhone Safari and Android Chrome):
1. Open Record video → the logo shows in the top-right corner of the preview
2. Background → Blur: "Loading the person cut-out…" (first time, about 14 MB), Record waits, then the room is
   blurred and you are sharp. Move your hands and head: check the edges; try Edge softness
3. Background → Image: try each example and Upload image… with your own; reload the page → your image is still
   there
4. Green screen (if you have a green cloth): raise Tolerance until the cloth is gone
5. Branding: switch on Site address and Title, change the texts, move the logo to another corner, Replace logo…
   with your own logo; Default logo brings back the crescent
6. More: the framing guide shows over the preview; the mic meter moves when you talk; stay silent 4 s → "No sound
   from the microphone"; Mute → the warning goes
7. Laptop: Space starts the countdown, Space again stops; ↑ ↓ change the speed; P pauses the text
8. After a take: move Trim start / end, Play trimmed, Download (the file opens on the device), Accept
9. The saved video: starts and ends at the trim marks, shows the background / logo / address / title (title gone
   after its seconds), is not mirrored, sound clear and at an even level, 720×720
10. Everything off (Background None, Logo / Address / Title off) → records as before
11. Phone: is the preview smooth with Blur on? (if it stutters, tell me the phone model)

## 2026-12-24 — Admin: record a square video from the camera, with teleprompter (released in 1.0.28)

Investigation: possible in the browser (`getUserMedia` + `MediaRecorder`) on laptop and phone. The site is on
HTTPS (Render), which camera access needs. The recording goes through the same upload pipeline as a file
(chunks → `/admin/video/chunk` → finish → ffmpeg → R2), so no new storage or DB work.

Decisions: centre-crop recordings to square (uploads keep the black bars) · all four admin pages (Moon,
Tertiary I, Tertiary II, Secondary) · max 3 minutes, auto-stop · phone: front camera first, switch to back ·
mute option (sound on by default) · ask "Discard recording?" before closing the dialog / leaving the page with
a recording not accepted.

Teleprompter decisions: text = the card's forecast text, editable for this take only (the saved forecast text
is not changed) · shown in a see-through band over the top third of the preview (near the lens) · Record →
3-2-1 countdown → recording + scrolling start together; tap the text to pause/resume scrolling (recording goes
on) · settings: speed (also while recording), font size, reading-line marker, all remembered in this browser
(localStorage). The text is page UI only, it is never in the recorded video.

- [x] **(you)** Answer the open questions (crop vs. letterbox, camera, max length, which pages, mute, discard,
      teleprompter)
- [x] `moon_video.compress`: add a centre-crop mode to square (the camera records 16:9 / 4:3), used only for
      recordings; the finish route marks the upload as a recording. Uploaded files keep the padding
- [x] Check ffmpeg handles the browser formats: WebM (VP8/VP9 + Opus, Chrome/Android/Firefox) and MP4
      (H.264 + AAC, Safari/iPhone). The duration is often missing in recorded WebM → the page sends the measured length, so the % still works
- [x] Shared JS + recorder dialog for both admin templates (`admin_moon_forecasts.html`, `admin_text_forecasts.html`):
      "Record video" button → live preview with a square frame overlay → Start / Stop (timer, max length) →
      play back → **Accept** (upload) or **Retake**. Auto-stop at 3:00
- [x] Starts on the front camera, button to switch to the back one; mirror the front-camera preview only
      (the saved file is not mirrored)
- [x] Accept → the recorded Blob is sent through the existing chunk upload + finish route
      (file name e.g. `recording.webm`), with the same replace confirmation and progress
- [x] Mute toggle (records video only, no audio track); "Discard recording?" on close / `beforeunload`
- [x] Teleprompter: band over the top third of the preview, text from the card (an edit box before recording,
      prefilled with the card text, changes not saved), 3-2-1 countdown, smooth scroll (`requestAnimationFrame`),
      tap to pause/resume, speed slider usable while recording, font size, reading-line marker, settings in
      localStorage, scroll resets on Retake, teleprompter on/off switch
- [x] Errors: no camera / permission refused / browser without `MediaRecorder` → clear message, upload still works
- [x] Release the camera when the dialog closes (stop all tracks)
- [x] Automated test in headless Chrome with a fake camera (desktop + phone size): record, teleprompter scroll /
      pause / speed, retake, mute, accept → real chunk/finish/status routes + ffmpeg → 720×720; discard prompt;
      settings kept (R2 replaced by a local folder in the test)
- [x] Docs (PROJECT_LOGIC 2.7 item 8 + 2.8 item 4, EN + HE)
- [ ] **(you)** Test on real devices (steps below): laptop webcam, iPhone Safari, Android Chrome
- [x] Release notes, version bump, commit, push

Test steps (laptop, then phone):
1. Open `/admin/moon-forecasts` (and one text admin page) on `https://astrooutlook.com`, logged in as admin
2. On one card click **Record video** → the browser asks for camera + microphone → allow
3. Check the preview shows the square frame; on a phone switch front/back camera
4. Record about 10 s, Stop → the recording plays back; click **Retake** once, record again, Stop
5. Click **Accept** → confirm the replace → progress: uploading, shrinking, saving
6. The card shows the new video and "Video updated: <now>"; play it: square 720×720, sound in sync, not
   rotated, not mirrored, no black bars
7. Open the public page for that forecast and check the same video is shown
8. Refuse the camera permission once → a clear message, nothing uploaded
9. Record past 3:00 → recording stops by itself at 3:00
10. Upload a normal wide file the old way → it still gets black bars (not cropped)
11. Turn on mute, record, accept → the saved video has no sound
12. Record, then close the dialog without accepting → "Discard recording?"; also try leaving the page
13. Teleprompter: open it → the card's text is shown; shorten it in the edit box → after saving, the card's
    forecast text is unchanged
14. Press Record → 3-2-1 → recording and scrolling start together; change speed while recording; tap the text
    to pause and resume; the recording timer keeps going
15. Change font size and the reading line, reload the page → the settings are kept
16. Play back the saved video → no teleprompter text in it
17. Phones to cover: iPhone Safari (MP4) and Android Chrome (WebM)

## 2026-12-24 — Release notes and TODO file

- [x] Create `RELEASE_NOTES.md`, backfilled from git history (1.0.1 – 1.0.27)
- [x] Create `TODO.md` (this file)
- [x] Add both rules to `CLAUDE.md` so they apply in every session
- [x] Commit and push with the next release (released in 1.0.28)

## 2026-12-24 — Tertiary II and Secondary admin pages (released in 1.0.27)

- [x] Shared admin page + routes for Tertiary I, Tertiary II and Secondary (`TEXT_TECHNIQUES`)
- [x] Videos under the forecast on the main page (Tertiary II) and the Secondary Progression page
- [x] SQL file for `updated_at` on both texts tables
- [x] **(you)** Run `docs/sql/2026-12-24_tertiary2_secondary_texts_updated_at.sql` in Supabase
- [x] Docs (PROJECT_LOGIC EN + HE, database-schema), version bump, commit, push
- [x] Set `MOON_VIDEO_BASE_URL` in the local `.env`
- [ ] **(you)** Upload one real video on `/admin/tertiary2-forecasts` or `/admin/secondary-forecasts` and check
      it shows under the forecast on the public page (not yet tested end to end with R2)
