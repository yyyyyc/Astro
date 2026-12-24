# TODOs

The steps of every change, newest first. Each change gets a heading with its date and title, and a checklist
that is ticked off as the work is done. Steps left open are still to do (for Claude or for you; steps for
you are marked **(you)**).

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
