# Project Logic — Business Logic Documentation

**Languages:** [English](#english) · [עברית](#hebrew)

**Basis:** written from the actual source code (`app.py`, `templates/*.html`) and the live database
contents, as of version 1.0.3. Labels used throughout:

- ✅ **Implemented**: present and working in the code.
- ❌ **Not implemented**: not found anywhere in the code or database.
- ❓ **Needs clarification**: implemented, but the intended rule is uncertain.

---

<a id="english"></a>

# English

## 1. Purpose of the website

The website gives a person astrological forecasts based on the **position of the Moon**, calculated
with several timing techniques, and on the **progressed Sun** (one page). For each result it shows a ready-made forecast text, in Hebrew, taken
from a database.

It answers four questions, plus a Hebrew landing page for ad campaigns:

| Technique | Page | Question answered | Status |
|---|---|---|---|
| Tertiary I | Main page | Where is my Tertiary I progressed Moon on a given date? | ✅ |
| Tertiary II | Main page | Where is my Tertiary II (minor-progressed) Moon on a given date? | ✅ |
| Secondary Progression | Secondary Progression page | Where is my secondary-progressed (day-for-a-year) Moon on a given date? | ✅ |
| Progressed Sun | Progressed Sun page (`/progressed-sun`) | Where is my secondary-progressed (day-for-a-year) Sun on a given date, and for which dates does that degree's forecast hold? | ✅ (texts are placeholders ❌) |
| Moon of Transit | Moon of Transit page | Which sign is the real Moon in right now, when does it move on, and what does that mean for me? | ✅ |
| Moon of Transit (landing) | `/lp/moon` | Same as Moon of Transit, as a short guided funnel in Hebrew for visitors from ads (e.g. Facebook) | ✅ |
| Landing subscribers admin | `/admin/subscribers` | View and edit landing page subscribers and their e-mail log | ✅ |
| Moon forecasts admin | `/admin/moon-forecasts` | See the video and edit the text of every Moon of Transit house + group; upload a new square video, or record one with the camera and a teleprompter (compressed on the server, stored in Cloudflare R2) | ✅ |
| Tertiary I forecasts admin | `/admin/tertiary1-forecasts` | See the video and edit each of the 29 Tertiary I texts (each shared by many sign + degree results); upload, record (camera + teleprompter) or delete a square video per text | ✅ |
| Tertiary II forecasts admin | `/admin/tertiary2-forecasts` | The same for the 36 Tertiary II texts (one per sign + decan) | ✅ |
| Secondary forecasts admin | `/admin/secondary-forecasts` | The same for the 27 Secondary Progression texts | ✅ |
| Progressed Sun forecasts admin | `/admin/progressed-sun-forecasts` | The same for the 27 Progressed Sun texts | ✅ |
| General videos admin | `/admin/general-videos` | Record or upload videos that are not forecasts (square, 9:16 or 16:9), each with a tag and a text shown under it; the code loads them by tag (first use: the `/lp/moon` intro) | ✅ |
| Scheduled e-mails (test) | Render Cron Job + `/admin/recipients` | Sends the current Moon of Transit forecast by e-mail to test recipients on the days and times they chose | ✅ |
| Forecast update e-mails | Render Cron Job + `/lp/moon/unsubscribe/…` | Sends a confirmation e-mail right after sign-up (double opt-in), then sends confirmed landing page subscribers their own forecast once per Moon sign; off until `LANDING_WELCOME` / `LANDING_UPDATES` are set | ✅ |

The site is **free and open**. There are no user accounts or payments (see section 8). The only login is the
password-protected admin page (2.5).

## 2. User workflows

### 2.1 Tertiary I and II (main page)

1. The user opens the main page. Birth date and progression date are pre-filled with today, birth
   time with 12:00, and the place with the user's current location if the browser allows it.
2. The user enters birth date, birth time and place of birth, and chooses a progression date.
   - A Sun-sign symbol appears next to the birth date as it is typed.
   - The place must be picked from the search suggestions.
3. The user clicks **Calculate Tertiary Progressions**.
4. The site shows a summary (timezone, UTC offset at birth, birth time in local and UTC, days elapsed),
   then two results: the **Tertiary I** Moon and the **Tertiary II** Moon. Each shows the sign, the
   degree with minutes and seconds, and the "progressed chart date" it was calculated for.
5. The user **clicks a Moon row** to see the forecast text for that result.
6. **Forecast video** ✅: when the text of that result has a video (uploaded on `/admin/tertiary1-forecasts` or
   `/admin/tertiary2-forecasts`, 2.8), it is shown under the text, square, with its poster; it does not play by
   itself. `/forecast/tertiary1` and `/forecast/tertiary2` return it as `video` (`null` when there is none, or
   when R2 cannot be read; the text is still shown).

### 2.2 Secondary Progression

1. The user clicks **Secondary Progression** on the main page.
2. The form is the same as the main page and pre-filled the same way.
3. The user clicks **Calculate Secondary Progression**.
4. The site shows a summary (timezone, birth local/UTC, progression date, age in years), the progressed
   Moon's sign and degree, and **the forecast text appears automatically**, with no extra click.
5. **Forecast video** ✅: when that text has a video (uploaded on `/admin/secondary-forecasts`, 2.8), it is shown
   under the text, as in 2.1 item 6. `/forecast/secondary` returns it as `video`.

### 2.3 Moon of Transit

1. The user clicks **Moon of Transit** on the main page.
2. On opening, the page fills in the current date and time, detects the current location, and
   **calculates immediately**. The date of birth is pre-filled with the date 30 years ago.
3. The user can change the location (search, or "Use current location"), the date and time, and the
   date of birth (it may also be cleared).
4. The site shows:
   - the sign the Moon is in now, with the date and time it entered and will leave that sign;
   - a table of the current sign and the next 11 signs, each with its start, end and duration;
   - when a date of birth is given, the **house** the Moon occupies in each period, counted from the
     user's Sun sign.
5. The user clicks **Forecast** on any row to see its forecast text. Forecasts need a date of birth;
   without one the buttons are disabled.

### 2.4 Moon of Transit landing page (`/lp/moon`) ✅

A separate, Hebrew-only, right-to-left page with its own design, meant to be opened from ads. The main page
also links to it with the **✦ Landing Page** button.

1. The visitor arrives and an **intro video** plays in the centre of the screen: the general video with the
   tag `lp-moon-intro` (2.10) when the admin has stored one — its 9:16 version on a screen taller than wide, else
   16:9, else square, else whatever shape exists — with its text shown under it; otherwise the built-in file
   `media/videos/Intro_for_secondary_moon.mp4`. It waits on its first frame behind a large
   **▶ לצפייה בסרטון** (Watch the video) button; one tap plays it **with sound**. (Browsers never allow a
   video to start with sound before the visitor touches the page, so this tap is required.) A button
   lets the visitor **skip** to the form, and a mute button appears once the video plays. The intro screen fits the viewport exactly (no vertical scroll).
2. When the video ends (or is skipped, or fails to load), it **transforms into a zodiac wheel** and a
   form asks for the **date of birth**.
3. The visitor clicks **גלו את התחזית האישית שלי** (Reveal my personal forecast). The wheel **spins for about 4.5 seconds** and stops with the
   visitor's Sun sign under the pointer.
4. Right after the spin (no e-mail needed), the wheel transforms into the **forecast video**. The forecast
   card shows the symbol of the visitor's **Sun sign** (the sign named in its title), and a short summary says which sign the Moon is in now, which house that is for the visitor, and the time frame.
5. An **optional e-mail sign-up** (on phones right under the video; on wide screens under the forecast
   summary, beside the video, so the whole step fits one screen without scrolling) is titled "רוצים לקבל עדכון כשהתחזית משתנה? השאירו
   אימייל" (Want an update when the forecast changes? Leave your e-mail), with the e-mail field, the marketing
   consent checkbox, the **שלחו לי עדכונים** (Send me updates) button and the privacy notice. After a valid
   e-mail the title and form are replaced by "כמעט סיימנו: שלחנו מייל אישור לכתובת ‹address›…" (Almost done:
   we sent a confirmation e-mail to ‹address›; click the button in it to start receiving updates; check spam
   or Promotions if it did not arrive) and a **שינוי כתובת המייל** (Change e-mail address) button, which
   shows the form again filled with the address. Updates start only after the address is confirmed (double
   opt-in, 5.8 item 9). Once known to be confirmed (through the personal link, item 10), the box says
   "נעדכן אתכם במייל ‹address› כשהתחזית משתנה" (We will update you at ‹address› when the forecast changes). A changed address is saved as a new row; the previous one is
   kept. (The former step with Yaron's photo that required the e-mail
   before the forecast was removed.)
6. The forecast **text is not shown automatically**. The button **הצגת התחזית בטקסט** (Show the forecast
   as text) opens it in a pop-up window.
7. **בדיקה לתאריך לידה אחר** (Try another date of birth) returns to step 2.
8. **Remembered on this device** ✅: after a forecast, the date of birth is kept in the visitor's browser
   (`localStorage`, key `lpMoonVisitor`), and after a sign-up so is the e-mail. On the next visit the date
   field starts with the saved date, and the sign-up box shows its message straight away: "check your inbox"
   while the address is not known to be confirmed, otherwise "נעדכן אתכם במייל ‹address› כשהתחזית משתנה". A note under the date form says the date is kept only in the browser. **שכחו אותי במכשיר
   הזה** (Forget me on this device), shown when something is saved, clears it. Nothing about this is sent to
   the server. If the browser blocks storage, the page simply does not remember.
9. **Another device** ✅: a device that does not remember the visitor shows the sign-up form as usual.
   Entering an address that is already subscribed and confirmed shows the same message, adds no second row,
   sends no e-mail and does **not** change the stored Sun sign or consent (see 7). An address still waiting for
   confirmation gets the confirmation e-mail again (at most once per 30 minutes). The page never says "already
   registered", so nobody can find out whether an address is on the list.
10. **Personal link from an e-mail** ✅: the "לתחזית באתר" link in every update e-mail (and the button on the
   page shown after confirming) is
   `/lp/moon#s=<id>.<code>`, the code being an HMAC of the row id with `UNSUBSCRIBE_SECRET` (signed for this
   purpose only, so it cannot unsubscribe and an unsubscribe code cannot open it). The code is in the `#`
   part, which browsers never send to the server; a script at the top of the page removes it from the address
   before Google Analytics and the Meta Pixel load. The page sends it to `POST /lp/moon/visit` (read-only),
   which returns the address, the status (`active` = confirmed and receiving updates, `pending` = not
   confirmed yet, `unsubscribed`), the stored Sun sign and the current forecast. The page then skips the
   intro, spins the wheel to the Sun sign, shows the forecast and video, and, if active, shows "נעדכן אתכם
   במייל ‹address›…" (if pending, the "check your inbox" message) and remembers the address on this device;
   if the subscriber had unsubscribed, the form is shown filled with the address. A wrong or expired link: the page starts as usual.

### 2.5 Test e-mail recipients admin (`/admin/recipients`) ✅

An English page for the site owner, used to test scheduled e-mails (5.7). It is protected by HTTP Basic
login: user `ADMIN_USER` (default `admin`) and password `ADMIN_PASSWORD`. Without `ADMIN_PASSWORD` the page
is disabled. The main page links to it with the **⚙ Admin** button (visitors without the password get the
login prompt). The page asks search engines not to index it.

1. **Add or edit** a recipient: e-mail, first and last name, date of birth, time of birth (local, default
   12:00), place of birth (optional, chosen from the same place search as the other pages), timezone, run times (local
   `HH:MM`, comma separated), run days (Mon–Sun), language (`he`/`en`), marketing consent and active.
   The date of birth is typed as `dd/mm/yyyy` or picked from a calendar, like on the other pages, and the Sun
   sign appears next to it. The timezone is chosen from a list of all timezones, grouped by region, with their
   current UTC offset. The recipients table shows each date and time of birth with its Sun sign, and the place of
   birth with its coordinates. The time and place of birth are stored for future forecast types; the e-mails do
   not use them yet (the Sun sign is still taken at 12:00 UTC, as on the landing page).
2. **Send** sends the current forecast to one recipient immediately. It is logged with trigger
   `manual` and does **not** change `last_run` or the schedule.
3. **Delete** removes a recipient; their log rows are kept.
4. The **send log** shows the latest 200 attempts with status, Moon sign, house, group, subject, provider
   message ID and error.

### 2.6 Landing page subscribers admin (`/admin/subscribers`) ✅

An English page for the site owner, with the same login and protections as 2.5 (both pages link to each
other). It shows `tbl_landing_emails` and `tbl_landing_email_log` (5.8).

1. **Status bar:** the current values of `LANDING_UPDATES`, `LANDING_WELCOME` (the confirmation e-mail), `EMAIL_DRY_RUN`, whether
   `UNSUBSCRIBE_SECRET` is set, and the current Moon period key.
2. **Filter** by part of the e-mail; it filters both tables.
3. **Subscribers table:** id, e-mail, Sun sign, updates on/off, confirmed (time, or "not yet" with the time
   of the last confirmation e-mail), consent, unsubscribed at, last update key
   (tagged "current" when it is the current period), number of successful sends, last send, created.
4. **Edit:** e-mail, Sun sign (or none, which stops e-mails), last update key (`YYYY-MM-DDTHH:MMZ` or empty,
   with shortcuts for the current period / due now / empty), updates active, confirmed (ticking it confirms
   the address without the e-mail link; unticking stops updates until confirmed) and marketing consent. Turning
   updates off sets `unsubscribed_at`; turning them on clears it. Turning updates off/on is logged as
   `unsubscribed`/`resubscribed` with note `admin`, other changes as `admin_edit` with what changed.
5. **Make due:** sets `last_update_key` to an old value, so the cron job sends the current update at its next
   run (if `LANDING_UPDATES` is `dry_run`/`on`, 08:00–21:00 Israel time). Logged as `admin_edit`.
6. **Send now:** sends the current update e-mail right away (a dry run when `EMAIL_DRY_RUN=1`), without
   changing `last_update_key`.
7. **Send confirmation** (only for an active, unconfirmed subscriber): sends the confirmation e-mail again
   right away, without the 30-minute limit (a dry run when `EMAIL_DRY_RUN=1`).
8. **Delete:** removes the subscriber; their log rows are kept, and an `admin_edit` row records the deletion.
9. **E-mail log:** the latest 200 rows: time, subscriber, status, note, period key, Moon and Sun sign, house,
   group, subject, message ID, error.

### 2.7 Moon of Transit forecasts admin (`/admin/moon-forecasts`) ✅

An English page for the site owner, with the same login and protections as 2.5 (the admin pages link to each
other). It lists every row of `tbl_moon_of_transit_daily_forecasts` (house 1–12 × forecast group), grouped by
house, with jump links to each house.

1. **Video:** the same video the landing page shows for that house + group (`moon_forecast_videos`, 5.6
   video rules): the 1:1 file with its poster, and links to the 1:1 and 9:16 files. When there is no
   per-house file, a demo video is shown and tagged "demo video"; "video v1" means the group uses version 1.
2. **Text:** the forecast text from `tbl_moon_of_transit_daily_forecasts_texts`, in an editable Hebrew (right to
   left) box. **Save** (or Ctrl+S) writes it at once, through the `forecast_id` of that house + group; if
   the text row is missing it is created. Line breaks are kept; spaces at the start and end are removed.
   An empty text is refused (so a text cannot be wiped by mistake); at most 20,000 characters.
3. **Undo changes** brings back the last saved text. Unsaved cards are outlined, their house is marked in the
   jump bar, and the browser warns before leaving the page.
4. A saved text is used at once by the landing page, `/forecast/moon-transit` and the e-mails. Edits are not
   logged and there is no history of earlier texts.
5. **Upload square video (vG)** ✅ on every card: the owner picks the raw 1:1 export; after a confirmation it
   is stored as `house-HH-vG-square.mp4` + `.jpg` poster, where G = the card's group (an existing file of that
   name is replaced). Steps:
   - The browser sends the file in 4 MB chunks (`POST /admin/video/chunk`, shared with 2.8), so no request is
     large or long (no Cloudflare request size limit, no worker timeout); a failed chunk is retried. At most 2 GB.
   - `POST /admin/moon-forecasts/video/finish` starts one background job on the server: the video is
     compressed exactly as by `prepare_moon_videos.py` (`moon_video.py`: 720×720, H.264 CRF 28 "slow",
     AAC 96k, fast start; `MOON_VIDEO_FFMPEG_THREADS`, default 2), a poster is taken from second 1, and both
     files are uploaded to the Cloudflare R2 bucket (poster first). ffmpeg comes from the `imageio-ffmpeg` package
     (a recent version, used before any ffmpeg on the server's PATH, which is an old 4.4).
   - The page polls `GET /admin/video/status/<id>` (shared with 2.8) and shows a progress bar
     (uploading → shrinking % → saving to R2); when done, the card plays the new video.
   - Only one video is processed at a time, across this page and 2.8; a second one is refused until the first is done. A job with no
     news for 20 minutes (e.g. the server restarted) is reported as stopped. Temp files are deleted after
     the job; leftovers older than a day are swept.
   - The upload button is off, with the reason shown, when an `R2_*` setting, `MOON_VIDEO_BASE_URL` or ffmpeg
     is missing. Uploads are not logged; the replaced file is not kept.
6. **Delete video** ✅ appears only on a card that has a video of its own version (version = group). After a
   confirmation, `POST /admin/moon-forecasts/video/delete` removes all files of that house + version from R2:
   square and portrait `.mp4` and their `.jpg` posters. The card then shows what the landing page now shows:
   the v1 video, or a demo video when v1 itself was deleted (deleting v1 affects every group of that house
   that has no video of its own). Refused while a video for that card is being uploaded. Not logged; cannot
   be undone.
7. **Last updated labels** ✅ (Israel time, dd/mm/yyyy hh:mm):
   - **Video:** the upload time of the file in R2 (its last-modified time). A card that shows another
     version's video says so ("Shared v1 video, updated: …").
   - **Text:** `updated_at` of `tbl_moon_of_transit_daily_forecasts_texts`, set to `now()` by **Save**. Texts
     last saved before this column was added (2026-12-22) show "not recorded". Before the column exists the
     page works without text dates.
8. **Record video (vG)** ✅ on every card (and on the 2.8 pages): films a new video with the laptop or phone
   camera in the browser (`static/admin/recorder.js` + `recorder-fx.js` + `.css`, shared by all four pages), with
   a teleprompter, a background, branding, trim and sound clean-up.
   - **Camera:** starts on the front camera (laptop webcam / phone selfie camera); **Switch camera** appears when
     there is more than one. The front camera preview is mirrored; the recording is not. **Mute** records
     without sound; with no microphone (or the microphone refused) the video is recorded without sound.
     The camera needs HTTPS (or localhost); without camera support, or with the permission refused, the dialog
     says so and **Upload square video** still works.
   - **Square:** with a background or any branding on, each camera frame's centre square is drawn into a
     720×720 canvas (`recorder-fx.js`) and that canvas is recorded, so the preview shows exactly what is saved.
     With everything off, or in a browser that cannot record a canvas, the camera picture (16:9 / 4:3) is
     recorded as it comes and the preview shows the centre square. Either way the server cuts the centre square
     (`moon_video.compress(fit="crop")`; a canvas take is already square). Uploaded files keep the black bars
     (`fit="pad"`).
   - **Background** ✅ (section "Background"): **None** (the room; the default and the fallback), **Blur** the
     room (strength 1–10), **Image** (five painted examples: night sky, moon glow, violet, dawn, zodiac wheel,
     or your own image, cut to a square and kept in this browser, localStorage `astroAdminBg`), **Green
     screen** (a real green or blue cloth behind you: keyed out with a tolerance, the colour's spill taken off
     the edges, replaced by the chosen image). Blur and Image cut the person out with MediaPipe's selfie
     segmenter (`static/admin/vendor/mediapipe/`, Apache 2.0, about 14 MB, loaded the first time such a
     background is chosen; **Record** waits until it is ready). **Edge softness** 0–10. If the cut-out cannot
     start, the page says so and the room is shown as it is. Slow devices: the cut-out runs every other frame,
     the green key at a lower size.
   - **Branding** ✅ (section "Branding"), each part on/off: **Logo** (on by default; the site's crescent logo
     `static/favicon.svg`, or your own via **Replace logo**, kept in localStorage `astroAdminLogo`; corner and
     size 6–30 %), **Site address** (text, default `astrooutlook.com`, a pill at the bottom), **Title** (a
     lower-third band for the first 2–15 seconds, then it fades; the text is prefilled — Moon: "הירח בבית
     ה-N", text pages: the technique name — and is for this take only). The branding is drawn into the video
     and is never mirrored.
   - **Recording:** **Record** → 3-2-1 countdown → recording; timer shown; stops by itself at 3:00. Then the take
     plays back with **Trim** (start and end sliders, **Play trimmed**), **Accept and upload**, **Retake** and
     **Download** (saves the take as recorded to the device). The browser records WebM (Chrome, Android, Firefox) or
     MP4 (Safari, iPhone) at about 2.5 Mbit/s; ffmpeg reads both. The camera is turned off while reviewing and
     when the dialog closes.
   - **Teleprompter:** a see-through band over the top of the preview (near the lens) shows the card's text (the
     text in the card's box, also unsaved edits). **Edit text** changes it for this take only; the forecast text
     is not saved or changed. It starts scrolling with the recording; a tap pauses / resumes it (the recording
     goes on); dragging or the mouse wheel moves it. Settings: on/off, speed 1–10 (0.1–1 lines a second, can be
     changed while recording), text size 18–60 px, reading-line marker; kept in this browser (localStorage
     `astroAdminPrompter`). The text is page UI only and is never in the video.
   - **Helpers** ✅ (section "More"), each on/off: **Framing guide** (face oval, eye line and thirds over the
     preview), **Mic level meter** (with "No sound from the microphone" after 4 s of silence while not muted),
     **Sound clean-up** (on by default). Keys on a laptop: **Space** record / stop (cancels the countdown, plays /
     pauses the review), **↑ ↓** text speed, **P** pause the text, **Esc** close. The guide, meter and warning
     are page UI only. All these settings are kept in localStorage `astroAdminPrompter`.
   - **Accept and upload** asks the same replace confirmation as an upload, closes the dialog and sends the
     recording through the same steps as item 5 (chunks, finish, status), with `recorded: true` (centre crop),
     its length in seconds (`duration`, for the progress % when the file does not say), `trim_start` /
     `trim_end` when trimmed (ffmpeg keeps only that part, cut exactly) and `clean_audio` when Sound clean-up is
     on and the take has sound (ffmpeg `moon_video.CLEAN_AUDIO`: rumble filter below 80 Hz, noise reduction,
     loudness to -16 LUFS, then a fixed mono/stereo channel layout, which older ffmpeg versions need). The server accepts these options only for recordings (`recording_options`).
   - Closing the dialog (✕ or Esc) or leaving the page while recording, or with a take not yet accepted, asks
     "Discard recording?".

### 2.8 Tertiary I, Tertiary II, Secondary and Progressed Sun forecasts admin ✅

Four English pages for the site owner, with the same login and protections as 2.5, in the same style as 2.7:
`/admin/tertiary1-forecasts`, `/admin/tertiary2-forecasts`, `/admin/secondary-forecasts` and
`/admin/progressed-sun-forecasts`. They are one page
(`templates/admin_text_forecasts.html`) with a settings entry per technique (`TEXT_TECHNIQUES` in `app.py`).
In each technique the 360 sign × degree rows share fewer texts (section 6), so **a card is one text**
(`forecast_id` of the texts table), not one sign + degree. Cards take one row each.

| | Tertiary I | Tertiary II | Secondary | Progressed Sun |
|---|---|---|---|---|
| Texts table | `tbl_tertiary1_forecasts_texts` (29) | `tbl_tertiary2_forecasts_texts` (36) | `tbl_secondary_progression_forecasts_texts` (27) | `tbl_progressed_sun_forecasts_texts` (27) |
| Cards grouped by | Cardinal / Fixed / Mutable | sign (3 cards each: 0°–9°, 10°–19°, 20°–29°) | Cardinal / Fixed / Mutable | Cardinal / Fixed / Mutable |
| Video folder in R2 | `tertiary1/` | `tertiary2/` | `secondary/` | `progressed_sun/` |
| Video shown on | main page, under Tertiary I | main page, under Tertiary II | Secondary Progression page | Progressed Sun page |
| `updated_at` added by | `docs/sql/2026-12-24_tertiary1_texts_updated_at.sql` | `docs/sql/2026-12-24_tertiary2_secondary_texts_updated_at.sql` | same file | `docs/sql/2026-12-29_progressed_sun_forecasts.sql` (creates the tables) |

Items 1–6 below describe Tertiary I; the other pages work the same way with the values in the table.
The Progressed Sun page needs its SQL file to have been run: until then it cannot open (the tables do not exist).
In Secondary, text 6 is used by the cardinal signs (6°, 15°, 24°) and by the mutable signs at 0°, so it is shown
under Cardinal with a **Mixed** tag (the data is left as it is). Until a page's SQL file has been run, the page
says so and shows no text dates.

1. **Grouping:** cards are grouped by the signs that use them: **Cardinal** (Aries, Cancer, Libra, Capricorn:
   texts 1–9), **Fixed** (Taurus, Leo, Scorpio, Aquarius: 10–19), **Mutable** (Gemini, Virgo, Sagittarius,
   Pisces: 20–29), with jump links. The grouping is worked out from the data, not fixed in code (a text used
   by signs of more than one group would be shown under "Mixed", one used by none under "Unused").
2. **Used by:** each card lists the signs and degrees that use the text, e.g. "Aries, Cancer, Libra, Capricorn:
   1°, 10°, 19°, 28°", and how many results that is. A **Find** box in the jump bar takes a sign + degree and
   scrolls to the card of the text it uses.
3. **Text:** editable Hebrew (right to left) box. **Save** (or Ctrl+S) updates that `forecast_id` in
   `tbl_tertiary1_forecasts_texts`, and the change is live at once on the main page **for every sign + degree
   listed on the card**. Only existing text rows are updated: the page never creates texts and never changes
   which sign + degree uses which text. Same rules as 2.7: line breaks kept, ends trimmed, an empty text
   refused, at most 20,000 characters; **Undo changes**, unsaved cards marked, warning before leaving. Not
   logged; no history of earlier texts.
4. **Upload square video** ✅: same steps as 2.7 item 5 (4 MB chunks, server compression to 720×720, poster,
   R2, progress bar, one video at a time across both pages). The file is stored as
   `tertiary1/text-NN-square.mp4` + `.jpg` poster (NN = forecast_id, two digits), in the same bucket and
   prefix as the Moon videos; an existing file of that name is replaced. Only the square shape is used.
   Finish: `POST /admin/tertiary1-forecasts/video/finish`. **Record video** ✅ works as in 2.7 item 8 (camera +
   teleprompter with the card's text, same finish route).
5. **Delete video** ✅ appears only on a card that has a video. After a confirmation,
   `POST /admin/tertiary1-forecasts/video/delete` removes its `.mp4` and `.jpg` from R2 (and a portrait file,
   if one was ever stored). The main page then shows that forecast without a video. Refused while a video for
   that card is being uploaded. Not logged; cannot be undone.
6. **Last updated labels** ✅ (Israel time): video = upload time of the file in R2; text = `updated_at` of
   `tbl_tertiary1_forecasts_texts`, set to `now()` by **Save** (added by
   `docs/sql/2026-12-24_tertiary1_texts_updated_at.sql`; before it is run the page works without text dates,
   and texts not saved since show "not recorded").

### 2.9 Progressed Sun ✅

1. The user clicks **Progressed Sun** on the main page (`/progressed-sun`).
2. The form is the same as the Secondary Progression page (2.2) and pre-filled the same way.
3. The user clicks **Calculate Progressed Sun**.
4. The site shows a summary (timezone, birth local/UTC, progression date, age in years), the progressed
   Sun's sign and degree, and **the dates of this degree**: when the progressed Sun entered its current whole
   degree and when it reaches the next one (about a year apart; local dates at the birth place; "before birth"
   when the person was born inside that degree).
5. **The forecast text appears automatically** (`/forecast/progressed-sun`), by sign + whole degree (section 6).
   ❌ The 27 texts are **placeholders** ("טקסט זמני — שמש מתקדמת, קבוצה N, טקסט M…") until the real texts are
   written on `/admin/progressed-sun-forecasts` (2.8).
6. **Forecast video** ✅: as in 2.2 item 5, from `/admin/progressed-sun-forecasts`.
7. Until `docs/sql/2026-12-29_progressed_sun_forecasts.sql` has been run, the calculation works and the
   forecast area says "Progressed Sun forecasts are not available yet."

### 2.10 General videos admin (`/admin/general-videos`) ✅

Videos that are not forecasts (intros, explanations, …), which the code finds by **tag**.

1. **Add a video**: a **tag** (1–60 lower-case English letters, digits and single hyphens, e.g. `lp-moon-intro`;
   typed in upper case it is saved in lower case), a **shape** — square 1:1 (720×720), 9:16 (720×1280) or
   16:9 (1280×720) — and an optional **text** (up to 2,000 characters) shown under the video. A tag can have
   **one video per shape**; a second entry with the same tag + shape is refused. A table lists the tags the code
   uses (now only `lp-moon-intro`) and whether each has a video.
2. Each entry is a card: the video in its shape, its file name and upload time, **Upload video**, **Record
   video**, and the editable tag, shape and text with **Save** / **Undo changes** / **Delete**. The shape can be
   changed only while the entry has no video (the server also refuses it).
3. **Upload video** ✅: the same chunked upload, server-side shrinking (ffmpeg, H.264 CRF 28, to the shape's size),
   poster frame and one-video-at-a-time rule as 2.7 item 5. An uploaded file is fitted whole into the shape (black
   bars if needed). Stored in R2 as `general/video-<id>-<shape>.mp4` + `.jpg`, named by the row's id so the tag can
   be renamed. When it is stored, `video_updated_at` is set; it is also the `?v=` of the URL, so a replaced video
   is never served from a cache. Shrinking goes on in the server when the page is closed or reloaded: a reloaded
   page shows the running job on its card and follows it to the end, and a new upload for the same entry while it
   runs is refused with "An earlier upload of this video … is still being processed" and follows that job instead.
4. **Record video** ✅: the recorder of 2.7 item 8 in the entry's shape — the preview, the effects canvas
   (background, branding) and the framing guide take the shape; the entry's text is the teleprompter text. A
   recording is centre-cropped to the shape.
5. **Delete** ✅ (after a confirmation): removes the video and poster from R2, then the row. Refused while its
   video is being processed.
6. **Use in the code** ✅: `general_video(tag, prefer=("portrait", "square", "landscape"))` gives
   `{shape, url, poster, caption}` or None; `general_videos(tag)` gives every stored shape. Both are also template
   globals. Only entries with a stored video are returned. A lookup is kept 60 seconds per server worker (a change
   on the admin page clears it in that worker), so pages show a change within a minute. If the table is missing
   or the database cannot be read, the lookup returns nothing and the page uses its own default.
7. Until `docs/sql/2026-12-29_general_videos.sql` has been run, the page says so and adding is off.

## 3. Required user inputs

| Input | Tertiary I/II | Secondary, Progressed Sun | Moon of Transit | Format and rules |
|---|---|---|---|---|
| Birth date | Required | Required | — | `dd/mm/yyyy` |
| Birth time | Required | Required | — | Local time at the birth place, `HH:MM` |
| Place of birth | Required | Required | — | Must be chosen from the search list |
| Progression date | Required | Required | — | `dd/mm/yyyy`; must be on or after the birth date |
| Location | — | — | Required | Current location or chosen from the search list |
| Date and time | — | — | Required | `dd/mm/yyyy` and `HH:MM`, local to the location |
| Date of birth | — | — | Optional | `dd/mm/yyyy`; needed for houses and forecasts |

On the landing page (`/lp/moon`) the inputs are different:

| Input | Required | Format and rules |
|---|---|---|
| Date of birth | Yes | `dd/mm/yyyy`, typed or picked from a calendar dialog. The field starts filled with the date 30 years before today (the visitor can change it), and the dialog opens on that date if the field was cleared; a real date, from 1900, not in the future |
| E-mail | No (optional sign-up under the forecast video) | Standard address format, at most 254 characters. Saved in `tbl_landing_emails` (see section 7) |
| Marketing consent | No | Checkbox, unticked by default. Saved with the e-mail (see section 7) |
| Date, time, location | Not asked | The current moment is used; the browser's timezone is used only to display times |

- The **progression time cannot be entered**; it is always 12:00 local time. ❓ See section 9.
- Location is used **only to determine the timezone**. It does not change the Moon's position.
- **Place search** ✅ (`static/places.js`; every page with a place field): the **visitor's browser** asks Photon
  (`photon.komoot.io`, directly, because the public geocoders refuse the site's server: Nominatim answers HTTP 629 and
  Photon does not connect from Render). The typed text and the visitor's address therefore reach Photon (komoot).
  If Photon cannot be reached, the server's `/geocode` and `/reverse-geocode` are tried (same rules). Photon
  (`photon.komoot.io`,
  OpenStreetMap data, made for search-as-you-type), places only (cities, towns, districts, regions, countries), up to
  6 results without duplicate names, in English. **Hebrew** ✅: a query with Hebrew letters gets each place's local
  name, which is Hebrew in Israel ("הרצ" → "הרצליה, מחוז תל אביב, ישראל"); ❌ places abroad are not found by their
  Hebrew names ("לונדון" does not find London), because Photon has no Hebrew labels. The box and the list follow the
  typing direction. **Hebrew places abroad** ✅ (when `LOCATIONIQ_API_KEY` is set in Render): a Hebrew query first goes
  through the server (`/geocode?source=locationiq`) to LocationIQ's autocomplete (OpenStreetMap data, which keeps Hebrew
  names: "לונדון" → London), asking for Hebrew names; only places (towns, cities, regions, countries) are kept. The key
  stays on the server (the free plan cannot restrict it to the site). When LocationIQ supplied the list, it ends with
  "Search by LocationIQ.com" (required by the free plan, 5,000 requests a day). Without the key, or when LocationIQ
  finds nothing or fails, Photon is used as above. If Photon fails, Nominatim (OpenStreetMap) is tried; Nominatim's free
  service forbids autocomplete and blocks shared server addresses, so it is only the fallback. If both fail the list
  stays closed (the server answers 503 and logs the reply it got). The Nominatim fallback answers Hebrew queries in Hebrew.

## 4. Supported astrology calculation methods

**Common basis (all methods) ✅**

- **Body:** only the Moon is calculated. The Sun is used only to find the user's Sun sign.
- **Zodiac:** tropical, i.e. signs measured from the spring equinox of the date. Sidereal zodiac is
  not supported.
- **Viewpoint:** geocentric, the centre of the Earth.
- **Times:** all dates and times are local to the entered place and converted to UTC for calculation.
  Daylight-saving time is handled:
  - a time that occurs twice (clocks going back) is treated as standard time;
  - a time that does not exist (clocks going forward) is moved one hour later.

| Method | Rule | Status |
|---|---|---|
| Tertiary I | 1 day after birth = 1 sidereal month (27.321661 days) of life | ✅ ❓ |
| Tertiary II (Minor progression) | 1 sidereal month after birth = 1 year (365.24219 days) of life | ✅ ❓ |
| Secondary Progression | 1 day after birth = 1 year of life | ✅ ❓ |
| Progressed Sun | Secondary Progression (1 day after birth = 1 year of life), applied to the Sun | ✅ |
| Moon of Transit | Real current Moon position, plus whole-sign houses from the Sun sign | ✅ |
| Other planets, Ascendant, house cusps, aspects | — | ❌ |

## 5. Detailed logical flow

### 5.1 Tertiary I ✅

1. Convert birth (date + time) and progression date (at 12:00) to UTC, using the birth place's timezone.
2. `elapsed_days` = progression − birth. If negative → error "Progression date must be after birth date".
3. Progressed moment = birth + `elapsed_days / 27.321661` days.
   Example: at age 36.5, about 13,340 days of life give about 488 days after birth.
4. Calculate the Moon's tropical position at that moment: sign, degree, minutes and seconds.
5. Show it. Clicking the row looks up the forecast by sign + whole degree (section 6).

❓ The month length is the **sidereal** month (27.32 days). Some schools use the synodic month
(29.53 days) for Tertiary I. Confirm which is intended.

### 5.2 Tertiary II ✅

1. Same conversion and `elapsed_days` as Tertiary I.
2. Age in years = `elapsed_days / 365.24219`.
3. Progressed moment = birth + age × 27.321661 days.
   Example: at age 36.5, about 997 days after birth.
4. Calculate the Moon's position and show it. Clicking the row looks up the forecast by sign + whole
   degree.

❓ The page and code call this "Minor progression"; a code comment also describes it as "the converse of
Tertiary I", which it is not mathematically. Confirm that the minor-progression formula is the intended
definition of Tertiary II.

### 5.3 Secondary Progression ✅

1. Same conversion and `elapsed_days`.
2. Age in years = `elapsed_days / 365.24219`.
3. Progressed moment = birth + age **days**.
   Example: at age 36.5, about 36.5 days after birth.
4. Calculate the Moon's position, show it, and **automatically** load the forecast by sign + whole degree.

❓ The original request for this feature mentioned "PCA". The standard day-for-a-year method was
implemented. Confirm that this is what was meant.

### 5.4 "Journaly" ❌ ❓

**No feature named "Journaly" (or journal, or diary) exists** in the code, the templates or the database.

The closest implemented feature is **Moon of Transit**, whose forecasts come from
`tbl_moon_of_transit_daily_forecasts`, a "daily" forecast; "journalier" is French for "daily".
Its logic is documented in section 5.5. ❓ Confirm whether "Journaly" refers to Moon of Transit or
to a feature that is still planned.

### 5.5 Moon of Transit ✅

1. Take the chosen local date and time and convert it to UTC using the location's timezone.
2. Find the sign the Moon is in at that moment.
3. Find when the Moon **entered** that sign and when it **will leave** it, accurate to the minute as shown.
4. Repeat for the next 11 signs, one full lunar cycle of about 27 days. Each period usually lasts
   about 2–2.5 days.
5. If a date of birth is given:
   - **Sun sign** = the Sun's sign on that date, at 12:00 UTC.
   - **House** of each period = count of signs from the Sun sign to the Moon's sign, where the Sun's
     own sign is the 1st house (whole-sign houses from the Sun sign).
     Example: Sun in Aries, Moon in Virgo → 6th house.
6. **Forecast group** of each period:
   - if the chosen date and time is **before the midpoint** of that period → **group 1** (first half);
   - otherwise → **group 2** (second half).
   - Every period after the current one starts after the chosen time, so it **always gets group 1**. ❓
7. Clicking **Forecast** looks up the text by house + group (section 6).

### 5.6 Moon of Transit landing page ✅

1. **Sign step** (`POST /lp/moon/sign`): the date of birth gives the Sun sign (same rule as 5.5, at
   12:00 UTC). The wheel stops on that sign.
2. **Forecast step** (`POST /lp/moon/forecast`), requested while the wheel spins; it needs only the date of
   birth:
   - The Moon's sign is taken for **the current moment** (server clock). No location is needed, because
     the Moon's sign at a given instant is the same everywhere.
   - **House** and **forecast group** follow exactly the rules of 5.5 (whole-sign houses from the Sun
     sign; group 1 before the midpoint of the current sign's time frame, group 2 after).
   - The forecast text is looked up by house + group, as on the Moon of Transit page.
   - The browser's timezone is sent only to format the start and end times. If it is unknown or invalid,
     `Asia/Jerusalem` is used.
3. **Forecast video:** ✅ one video per **house + version**, where version = forecast group (group 1 →
   version 1, group 2 → version 2). Each video exists in two shapes: **1:1** (`square`), shown on every
   screen, phones included, and **9:16** (`portrait`), used only when no square file exists. The current 9:16
   exports hold a 16:9 picture between black bars, which on a phone filled the screen and pushed the
   forecast card out of view. On phones, after the intro the page title is hidden and the wheel and video
   are sized so the video is seen whole. File names:
   `house-01-v1-square.mp4`, `house-01-v1-portrait.mp4` … `house-12-v2-portrait.mp4`, each with a `.jpg`
   poster frame of the same name.
   - **Where the files live:** a public Cloudflare R2 bucket; `MOON_VIDEO_BASE_URL` is its public URL (plus
     the folder, if any). When it is not set, the server looks in `media/videos/moon/`.
   - **Which versions exist (with R2 settings):** when `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`,
     `R2_SECRET_ACCESS_KEY` and `R2_BUCKET` are set (optional `R2_VIDEO_PREFIX` = folder in the bucket), the
     server lists the bucket's `house-*` files (cached 60 seconds per worker) and decides **per house**: the
     group's own version if that house has it, else version 1, else a demo video. Each URL gets
     `?v=<upload time>`, so a replaced video is never served from a cache. If the listing fails, the last
     good one is kept; an empty listing (likely a wrong bucket or folder) is ignored and the rule below applies.
   - **Which versions exist (without R2 settings):** the `MOON_VIDEO_VERSIONS` environment variable (default `1`). A group whose
     version is not listed gets version 1. **Currently only version 1 exists**; set it to `1,2` once the
     version 2 videos are uploaded.
   - **Fallback:** with no base URL and no local files for that house, a random demo video
     (`media/videos/video_demo_*.mp4`) is shown. If a video fails to load, the page says the video is not
     available; the forecast text stays readable.
   - Single square videos can be uploaded from `/admin/moon-forecasts` (2.7 item 5), which compresses them the same way.
   - `prepare_moon_videos.py <input> <output>` compresses the exported files (720px, H.264, fast start),
     renames them to this scheme, makes the posters and lists any missing house or shape.
4. If the database is unavailable, the video and summary still appear, and the text pop-up says the text
   is not available right now.
5. **E-mail sign-up step** (`POST /lp/moon/subscribe`), optional, from the form under the forecast video:
   the e-mail is validated, and the e-mail, the consent choice and the **Sun sign** are saved in
   `tbl_landing_emails` (section 7). The page sends the date of birth with the sign-up; the server uses it
   only to work out the Sun sign and does not store it. A confirmation e-mail is then sent if the address is
   not confirmed yet (5.8 item 9). The answer is the same in every case. If saving fails, the visitor still
   sees the same message and the failure is logged without the address.
6. **Personal link step** (`POST /lp/moon/visit`), only when the page was opened from an e-mail link
   (2.4 item 10): checks the signed code and returns the subscriber's address, status (active / pending /
   unsubscribed), Sun sign and
   the same forecast data as step 4, worked out from the stored Sun sign. Read-only; a wrong code gives 404.
7. **Confirmation step** (`/lp/moon/confirm/<id>/<token>`), from the button in the confirmation e-mail
   (5.8 item 9).

**Design system** (`static/landing/ds.css`, `static/landing/ds.js`): every landing field uses the same
classes (`ds-field`, `ds-input`, `ds-btn`…) and the same validation rules, declared on the field
(`data-ds-rules="required date"` / `"required email"`). Error messages are in Hebrew, appear under the
field, and are announced to screen readers.

**Accessibility and mobile:** `lang="he" dir="rtl"`; labelled fields with linked hints and errors;
keyboard focus moves to each new step's heading; a skip button for the intro video; the text pop-up is a
native modal dialog (Esc closes it); animations are reduced when the visitor asks for reduced motion;
touch targets are at least 44px; layout works from 320px wide; text inputs are 16px to prevent zoom on
iOS. On screens at least 900px wide the wheel or video sits beside the step panel, so no step needs
vertical scrolling at common desktop heights; on phones, steps after the intro may scroll. Date fields
with `data-ds-picker="date"` get a calendar button that opens the browser's date dialog.
❌ The videos have no captions yet.

### 5.7 Scheduled Moon of Transit e-mails (test) ✅

`send_emails.py` runs as a **Render Cron Job every 5 minutes** (`*/5 * * * *`, UTC). Each run:

1. Reads the **active** rows of `tbl_test_recipients`.
2. Finds each recipient's **latest due slot**: a run time on a run day, in the recipient's timezone, that
   has already passed but by **no more than 1 hour**, and is later than `last_run`. Yesterday's slots are
   checked too, so a slot just before midnight still sends. A run that starts a few minutes late still
   sends; a slot missed by more than an hour (e.g. an outage) is skipped, so stale forecasts are never sent.
3. **Claims** the slot by setting `last_run` to now, only if no other run already did. This happens
   **before** sending, so the same slot is never sent twice, even if a run crashes after the send.
4. Builds the e-mail. **`forecast_type` is ignored for now: every recipient gets Moon of Transit**, with the
   same rules as the landing page (5.6): the Moon's sign at the current moment, the Sun sign from the date
   of birth, house and group as in 5.5, and the text from `tbl_moon_of_transit_daily_forecasts`. The start
   and end times are shown in the recipient's timezone. `language` chooses the wording around the text
   (`he` right-to-left, `en`); the forecast text itself is always the Hebrew text from the database.
5. Sends it through the **Brevo** transactional API (`BREVO_API_KEY`; sender `EMAIL_FROM`, a sender verified
   in Brevo, with the name `EMAIL_FROM_NAME`, default "Astro Forecast"). The sender is
   `forecast@astrooutlook.com`; the domain `astrooutlook.com` is authenticated in Brevo (DKIM, DMARC), and
   Brevo's link tracking uses the branded subdomain `em.astrooutlook.com`.
6. Writes one row to `tbl_test_email_log` per attempt: `sent`, `failed` (with the error) or `dry_run`.

`EMAIL_DRY_RUN=1` (or `--dry-run`) does everything except the actual send. `--check` only prints who is
due and changes nothing. The run exits with an error code when any send fails, so Render marks the run as
failed. `marketing_consent` is stored but does not affect sending yet. Times are stored in the database in
UTC.

### 5.8 Forecast update e-mails to landing page subscribers ✅

The same cron run (`send_emails.py`) then runs a second, independent job, switched by **`LANDING_UPDATES`**:
`off` (default, nothing happens), `dry_run` (everything except the send, logged as `dry_run`) or `on`.

1. **Recipients:** every row of `tbl_landing_emails` with `updates_active` true, a **confirmed** address
   (`confirmed_at` set, item 9) and a known `sun_sign`,
   **whether or not `marketing_consent` is ticked** (they asked for updates by signing up; the e-mails
   carry only the forecast, no offers). Rows saved before `sun_sign` existed are skipped.
2. **When:** once per **Moon sign** (about every 2.5 days), not at the mid-sign group change. E-mails go out
   only between **08:00 and 21:00 Israel time**; a change at night waits for 08:00.
3. **Which update:** `last_update_key` holds the start (UTC, to the minute) of the Moon sign period last sent.
   A stored start within 1 hour of the current one counts as the same period (the start is computed to about
   a second, so two runs may differ slightly). **Sign-up** sets it to the current period (for a new subscriber,
   or one returning after unsubscribing; a repeated sign-up keeps it), and **confirming** sets it to the period
   at that moment, so the first update comes with the next sign even when the sign changes at night. A row with no key (saved before this) is only marked, with no e-mail.
4. **Claim before send:** `last_update_key` is moved to the new period only if no other run moved it first,
   so a Moon sign is never sent twice.
5. **Content (Hebrew):** subject "הירח עבר למזל ‹Moon› – התחזית שלכם, בני מזל ‹Sun›"; which house that is for
   the subscriber and until when (Israel time); the forecast text for house + group at the moment of sending
   (5.5 rules); the personal link to `/lp/moon` (2.4 item 10); and an unsubscribe link. Sent through Brevo like 5.7, with the
   `List-Unsubscribe` and `List-Unsubscribe-Post` (one-click) headers.
6. **Log:** one row per attempt in `tbl_landing_email_log`. Subscription changes are logged there too
   (`update_key` empty): `unsubscribed` (note `link` for the confirm button, `one-click` for a mail client's
   unsubscribe, `admin`), `resubscribed` (note `sign-up; awaiting confirmation` when an unsubscribed address
   signs up again on the page, or `admin`), `confirmed` (note `link`) and `admin_edit` (2.6; also an admin
   confirming by hand). Only a real change is logged; a second unsubscribe or confirm click adds nothing. A
   failure to write the log row never undoes or blocks the change.
7. **Unsubscribe** (`/lp/moon/unsubscribe/<id>/<token>`): the token is an HMAC of the row id with
   `UNSUBSCRIBE_SECRET`, so a link cannot be guessed or changed to another person. Opening the link shows a
   confirm button (mail scanners open links, so opening alone changes nothing); confirming, or a mail client's
   one-click unsubscribe, sets `updates_active` false and `unsubscribed_at`. Signing up again on the page sets
   `updates_active` back to true but clears `confirmed_at`: the address must be confirmed again (so nobody
   else can re-subscribe it), and updates restart from the next Moon sign. With `LANDING_UPDATES=on` and no
   `UNSUBSCRIBE_SECRET`, the job sends nothing.
8. `SITE_URL` (default `https://astrooutlook.com`) is the base of the links in the e-mail.
9. **Confirmation e-mail (double opt-in)** ✅: updates go only to an address whose owner confirmed it, so
   an address typed by someone else, on purpose or by mistake, gets no automatic e-mails.
   - **Sending:** right after sign-up on `/lp/moon`, the **web service** (not the cron job) sends it in a
     background thread, so the page does not wait. Switched by **`LANDING_WELCOME`** on the web service
     (the name is from when this was a welcome e-mail): `off` (default; then nobody can confirm), `dry_run`
     or `on`; `EMAIL_DRY_RUN=1` also makes it a dry run. Sent to a new address, one returning after
     unsubscribing, or one still unconfirmed, **at most once per 30 minutes per address**
     (`confirm_sent_at`), so the form cannot be used to flood someone's inbox. A confirmed address gets
     nothing. Sent at any hour, only when the Sun sign is known. Needs `UNSUBSCRIBE_SECRET` and
     `BREVO_API_KEY`/`EMAIL_FROM` on the web service.
   - **Content (Hebrew), no forecast:** subject "אשרו את ההרשמה לעדכוני תחזית הירח"; that they asked for
     the Moon forecast for their Sun sign whenever the Moon changes sign (about every 2.5 days); a button
     **אישור ההרשמה** (Confirm sign-up) with the link; "not you? ignore this e-mail, we will not send you
     updates". No unsubscribe link or headers (it is a one-off, not a list e-mail). Logged in
     `tbl_landing_email_log` like an update, with the current period as `update_key`; recognised by its subject.
   - **Confirming** (`/lp/moon/confirm/<id>/<token>`, the token an HMAC of the row id signed for this purpose
     only): opening the link shows a page with the button **כן, אני רוצה לקבל עדכונים** (Yes, I want updates);
     opening alone changes nothing, because mail scanners open links. Confirming sets `confirmed_at`, sets
     `last_update_key` to the current period and logs `confirmed`. The page then says the sign-up is
     confirmed, with a button to the subscriber's personal forecast link (2.4 item 10). A second click says it
     is already confirmed; a link of an address that has since unsubscribed or was deleted says the sign-up is
     not active.
   - **Existing subscribers:** everyone who signed up before double opt-in was marked as confirmed
     (`docs/sql/2026-11-19_landing_confirmation.sql`).
   - ❌ No reminder e-mail and no automatic deletion of addresses that never confirm.

✅ **Own domain:** the site runs at `https://astrooutlook.com` (Render custom domain, DNS in Cloudflare;
`www` redirects to it, and `tertiary-progression.onrender.com` still works). E-mails are sent from
`forecast@astrooutlook.com`, a domain authenticated in Brevo; mail to that address is forwarded by Cloudflare
Email Routing. ❓ See section 9.

### 5.9 Progressed Sun ✅

1. Same conversion, age and progressed moment as Secondary Progression (5.3): birth + age **days**
   (one function, `secondary_progression` in `app.py`, with `body=ephem.Sun`).
2. Calculate the Sun's ecliptic longitude at that moment, show it, and **automatically** load the forecast by
   sign + whole degree.
3. **Dates of the degree** (`progressed_sun_degree_period`): search the ephemeris, forward and back from the
   progressed moment, for when the Sun is at the start of its current whole degree and at the next whole degree
   (to the second), and turn each back into a life date (birth + ephemeris days × 365.24219). The Sun never
   goes retrograde and moves about 1° a day, so a degree lasts about one year of life (slightly longer around
   the summer solstice, slightly shorter around the winter one).

## 6. Mapping calculation results to forecast texts ✅

Each technique has a mapping table and a texts table. Many results can share the same text.

| Technique | Lookup key | Mapping table | Rows | Distinct texts |
|---|---|---|---|---|
| Tertiary I | Moon sign + whole degree | `tbl_tertiary1_forecasts` | 360 (12 × 30) | 29 |
| Tertiary II | Moon sign + whole degree | `tbl_tertiary2_forecasts` | 360 | 36 |
| Secondary | Moon sign + whole degree | `tbl_secondary_progression_forecasts` | 360 | 27 |
| Progressed Sun | Sun sign + whole degree | `tbl_progressed_sun_forecasts` | 360 | 27 |
| Moon of Transit | House (1–12) + half (1–2) | `tbl_moon_of_transit_daily_forecasts` | 24 | 24 |

Rules:

- **Whole degree** means the degree is cut down, not rounded. For example, 13°59′ uses degree 13.
- Signs are numbered 1–12 in zodiac order: Aries = 1 … Pisces = 12.
- **Tertiary II data pattern:** each sign is split into three decans (degrees 0–9, 10–19 and 20–29),
  with one text per decan. The `tertiary` column holds the decan number, 1–3.
- **Tertiary I data pattern:** within each sign, texts repeat in a cycle of nine degrees. This comes
  from the data, not from the code.
- **Progressed Sun data pattern** (set by `docs/sql/2026-12-29_progressed_sun_forecasts.sql`; the code only
  reads the table): 3 groups of 9 texts, `forecast_id` = (group − 1) × 9 + text number.
  Group 1 = cardinal signs (Aries, Cancer, Libra, Capricorn), texts 1–9; group 2 = fixed (Taurus, Leo, Scorpio,
  Aquarius), 10–18; group 3 = mutable (Gemini, Virgo, Sagittarius, Pisces), 19–27. In every group, degrees
  1, 10, 19, 28 = text 1; 2, 11, 20, 29 = text 2; 3, 12, 21 = text 3; … 8, 17, 26 = text 8; 9, 18, 27 = text 9.
  **Degree 0** differs by group: group 1 = text 9, group 2 = text 3, group 3 = text 6.
- If no row is found, the user sees "No forecast found for this sign and degree." (or "…for this house.").
- Texts are in Hebrew and displayed right-to-left.

## 7. Database interactions ✅

- **Forecast texts are read-only for visitors.** Only the admin pages change them: `/admin/moon-forecasts`
  (2.7) saves Moon of Transit texts, and the Tertiary I, Tertiary II, Secondary and Progressed Sun admin pages (2.8) update
  existing texts of those techniques (they never insert texts or change the sign + degree mapping). The site stores nothing about users' calculations. The date of birth is not stored on the server (the landing page keeps it only in
  the visitor's own browser; see 2.4).
- **Landing page e-mails** ✅. Each valid address is saved once, in lower
  case, with the time it was first entered, in `tbl_landing_emails`, together with the visitor's **Sun sign**
  (`sun_sign`, for the personal update e-mails in 5.8; while the subscriber is active and confirmed a later
  sign-up does not change it, so a sign-up on another device with someone else's date of birth cannot switch
  their forecast; it is filled in if missing, and replaced by a sign-up while unconfirmed or after
  unsubscribing; NULL for rows saved before this column was added). `confirmed_at` is set when the owner
  confirms through the confirmation e-mail (5.8 item 9). `marketing_consent` is true only after
  the visitor ticks the checkbox, and a later submission without the tick does not clear it; a submission for
  an address that is already active and confirmed does not change it (only the owner's own sign-up counts).
  Addresses saved before the checkbox existed stay false. Forecast updates (5.8) go to every active,
  confirmed subscriber with a known Sun sign; marketing (offers) may be sent only where `marketing_consent`
  is true **and** the address is confirmed. Unsubscribing from updates
  is automatic through the link in each update ✅ (`updates_active`, `unsubscribed_at`); there is no automatic
  withdrawal of marketing consent or deletion ❌; those requests go to the address in `EMAIL_OF_CONSENT`,
  shown in the page's notice. ❓ See section 9.
- **General videos** ✅: `/admin/general-videos` (2.10) adds, edits and deletes rows of `tbl_general_videos`, and an
  upload sets `video_updated_at`; `/lp/moon` reads it to find its intro video (tag `lp-moon-intro`).
- **Test e-mail recipients and send log** ✅: the admin page (2.5) adds, edits and deletes rows in
  `tbl_test_recipients`. The cron job (5.7) updates `last_run` and inserts a row into `tbl_test_email_log`
  for every attempt.
- **Update e-mails** ✅: the cron job (5.8) updates `last_update_key` in `tbl_landing_emails` and inserts a row
  into `tbl_landing_email_log` for every attempt; sign-up sets `last_update_key` and the confirmation e-mail
  sets `confirm_sent_at` and adds a log row too; the confirm page sets `confirmed_at` and `last_update_key` and
  logs it; the unsubscribe page updates `updates_active` and `unsubscribed_at` and logs the change; the
  subscribers admin (2.6) edits and deletes rows of `tbl_landing_emails` and logs each change. These are the
  only other tables the site writes.
- **Meta Pixel** ✅: when `META_PIXEL_ID` is set, `/lp/moon` loads the Pixel and sends `PageView` on load and
  `Lead` once per visit after a valid e-mail sign-up. Automatic configuration is off, and the e-mail, date of birth and
  forecast are not sent. No other page has the Pixel.
- **Google Analytics 4** ✅: when `GA_MEASUREMENT_ID` holds a valid GA4 ID (`G-...`), every page loads the GA
  tag, which counts page views and Enhanced measurement events (scrolls, outbound clicks and similar). The site
  also sends `calculate_tertiary`, `calculate_moon_transit`, `calculate_secondary` and `calculate_progressed_sun` after a successful
  calculation, and `generate_lead` on `/lp/moon` once per visit, together with the Pixel's `Lead`. No event
  carries the e-mail, date of birth, place or results. There is no cookie consent banner ❌; see section 9.
- **Access** ✅: all tables have row level security on, and Supabase's public API roles (`anon`,
  `authenticated`) have no access. The site connects with its own database role through `ASTRO_DB_URL`.
- Database: Supabase PostgreSQL. The connection comes from the `ASTRO_DB_URL` environment variable.
  If it is missing, forecasts show an error, but calculations still work.
- Tables used: the five mapping/text pairs in section 6, `tbl_landing_emails`, `tbl_landing_email_log`,
  `tbl_test_recipients`, `tbl_test_email_log`, `tbl_general_videos` (2.10), and `tbl_signs` (sign names; used only by the `/signs` debug page).
- Calculations themselves do **not** use the database. Only forecast texts come from it.
- Schema details: `docs/database-schema.md`.

## 8. Free versus paid forecast logic ❌

**Not implemented.** Every feature and every forecast is available to everyone without sign-in.
There are no user accounts, subscriptions, payment handling, usage limits or "premium" texts. No
related tables exist in the database.

**Media files:** the `media/` folder is served at `/media/…`. The landing page uses the intro video,
Yaron's photo, the per-house forecast videos or the demo videos (section 5.6) and `og_moon.png` as its link preview image (1200×630). The demo
audio files are not used.

## 9. Business rules, validations and exceptions

**Validations ✅**

| Rule | Where | Message |
|---|---|---|
| Place must be chosen from the search list | All pages | "Please select a place from the autocomplete list." / "Please select a location from the list." |
| Dates must be `dd/mm/yyyy` | All pages | "Please enter dates as dd/mm/yyyy." |
| Progression date must be on or after birth | Tertiary, Secondary, Progressed Sun | "Progression date must be after birth date" |
| Required fields present | All calculations | "Missing fields: …" |
| Timezone must be found for the location | All calculations | "Could not determine timezone for this location" |
| Forecasts need a date of birth | Moon of Transit | Forecast buttons disabled: "Enter a date of birth to get forecasts" |
| Sign must be valid; degree 0–29 | Forecast lookups | "Unknown sign" / "Degree must be between 0 and 29" |
| House 1–12; group 1 or 2 | Moon of Transit forecast | "House must be between 1 and 12" / "Forecast group must be 1 or 2" |
| Current location unavailable | Moon of Transit | "Current location unavailable — please type a location." |
| Date of birth required, `dd/mm/yyyy`, real date, from 1900, not in the future | Landing page | "יש להזין תאריך לידה." / "יש להזין תאריך תקין…" / "תאריך הלידה לא יכול להיות בעתיד." (server: "תאריך הלידה אינו תקין.") |
| E-mail required, valid format | Landing page | "יש להזין כתובת מייל." / "יש להזין כתובת מייל תקינה…" (server: "כתובת המייל אינה תקינה.") |
| Valid unique e-mail; date of birth `dd/mm/yyyy`, from 1900, not in the future; birth time `HH:MM`; place of birth, if entered, chosen from the list; timezone from the list; at least one `HH:MM` run time and one run day; language `he`/`en` | Admin page | "Invalid e-mail" / "This e-mail already exists" / "Invalid date of birth (use dd/mm/yyyy)" / "Date of birth must be between 1900 and today" / "Invalid birth time (use HH:MM)" / "Please select the place of birth from the list" / "Unknown timezone: …" / "Invalid run time: …" / "Choose at least one run day" |

**Business rules ✅**

- The progression time is fixed at **12:00** local time on the progression pages (main, Secondary, Progressed Sun).
- On the main page, the progressed chart dates are shown in UTC (birth is shown in both local time and
  UTC); the subtitle says "All times in UTC via birth-place timezone".
- Moon of Transit always shows **12 periods**, starting with the one that contains the chosen time.
  That first period may have started in the past.

**Items needing clarification ❓**

1. **"Journaly"**: no such feature exists; does it mean Moon of Transit (daily forecasts)? (5.4)
2. **Tertiary I month length**: sidereal (27.32 days) is used; is that intended? (5.1)
3. **Tertiary II definition**: the minor-progression formula is used; is that intended? (5.2)
4. **Secondary Progression and "PCA"**: what did "PCA" refer to? (5.3)
5. **Fixed 12:00 progression time**: should users be able to enter it? It can shift the progressed Moon
   by up to about 0.25° in Tertiary I and 0.5° in Tertiary II.
6. **Moon of Transit future periods** always use forecast group 1. The database allows groups up to
   10, but only 1–2 exist. Are more groups planned?
7. **Sun sign from date of birth** is taken at 12:00 UTC. People born on a day the Sun changes sign may
   get the neighbouring sign. Should a birth time be asked for?
8. **Whole degree by truncation** is used for all forecast lookups; rounding was not chosen. Confirm.
9. **Landing page privacy:** should e-mails without marketing consent be kept, and may the Pixel and Google
   Analytics start before the visitor reads the notice or agrees to cookies (especially for visitors from Europe)? The wording needs legal review. Will the
   e-mails go to a mailing service?
10. **Scheduled e-mails:** the production recipients are decided (landing page subscribers, 5.8), the
    unsubscribe link exists, and the sending domain is verified in Brevo. Still open: the future of the test e-mails (5.7) and their `forecast_type` rule, and English forecast texts if `en`
    recipients should get English.

---

<a id="hebrew"></a>

<div dir="rtl">

# עברית

## 1. מטרת האתר

האתר מספק לאדם תחזיות אסטרולוגיות המבוססות על **מיקום הירח**, המחושב בכמה שיטות תזמון, ועל **השמש המתקדמת** (עמוד אחד). לכל תוצאה
הוא מציג טקסט תחזית מוכן בעברית, שנשלף ממסד נתונים.

האתר עונה על ארבע שאלות, ובנוסף יש לו עמוד נחיתה בעברית לקמפיינים:

| שיטה | עמוד | השאלה | סטטוס |
|---|---|---|---|
| Tertiary I ‏(טרשיארי I) | העמוד הראשי | היכן נמצא הירח המתקדם שלי בשיטת Tertiary I בתאריך מסוים? | ✅ |
| Tertiary II ‏(טרשיארי II) | העמוד הראשי | היכן נמצא הירח המתקדם שלי בשיטת Tertiary II (פרוגרסיה מינורית) בתאריך מסוים? | ✅ |
| Secondary Progression ‏(פרוגרסיה סקנדרית) | עמוד הפרוגרסיה הסקנדרית | היכן נמצא הירח המתקדם שלי בשיטת יום-לשנה בתאריך מסוים? | ✅ |
| Progressed Sun ‏(שמש מתקדמת) | עמוד השמש המתקדמת (`/progressed-sun`) | היכן נמצאת השמש המתקדמת שלי בשיטת יום-לשנה בתאריך מסוים, ובאילו תאריכים חלה התחזית של המעלה הזו? | ✅ (הטקסטים זמניים ❌) |
| Moon of Transit ‏(ירח בטרנזיט) | עמוד הירח בטרנזיט | באיזה מזל נמצא הירח האמיתי עכשיו, מתי יעבור הלאה, ומה המשמעות עבורי? | ✅ |
| ירח בטרנזיט (עמוד נחיתה) | `/lp/moon` | כמו ירח בטרנזיט, כתהליך קצר ומודרך בעברית למבקרים שמגיעים ממודעות (למשל פייסבוק) | ✅ |
| ניהול הנרשמים בעמוד הנחיתה | `/admin/subscribers` | צפייה ועריכה של הנרשמים בעמוד הנחיתה ושל יומן המיילים שלהם | ✅ |
| ניהול תחזיות הירח | `/admin/moon-forecasts` | צפייה בסרטון ועריכת הטקסט של כל בית + קבוצה בירח בטרנזיט; העלאת סרטון ריבועי חדש, או הקלטת סרטון במצלמה עם טלפרומפטר (נדחס בשרת ונשמר ב-Cloudflare R2) | ✅ |
| ניהול תחזיות Tertiary I | `/admin/tertiary1-forecasts` | צפייה בסרטון ועריכה של כל אחד מ-29 הטקסטים של Tertiary I (כל טקסט משותף לתוצאות רבות של מזל + מעלה); העלאה, הקלטה (מצלמה + טלפרומפטר) או מחיקה של סרטון ריבועי לכל טקסט | ✅ |
| ניהול תחזיות Tertiary II | `/admin/tertiary2-forecasts` | אותו דבר עבור 36 הטקסטים של Tertiary II (אחד לכל מזל + דקאן) | ✅ |
| ניהול תחזיות הסקנדרית | `/admin/secondary-forecasts` | אותו דבר עבור 27 הטקסטים של הפרוגרסיה הסקנדרית | ✅ |
| ניהול תחזיות השמש המתקדמת | `/admin/progressed-sun-forecasts` | אותו דבר עבור 27 הטקסטים של השמש המתקדמת | ✅ |
| ניהול סרטונים כלליים | `/admin/general-videos` | הקלטה או העלאה של סרטונים שאינם תחזיות (ריבועי, 9:16 או 16:9), לכל אחד תגית וטקסט שמוצג מתחתיו; הקוד טוען אותם לפי התגית (השימוש הראשון: סרטון הפתיחה של `/lp/moon`) | ✅ |
| מיילים מתוזמנים (בדיקה) | Render Cron Job + ‏`/admin/recipients` | שולח במייל את תחזית הירח בטרנזיט הנוכחית לנמעני בדיקה בימים ובשעות שבחרו | ✅ |
| מיילי עדכון תחזית | Render Cron Job + ‏`/lp/moon/unsubscribe/…` | שולח מייל אישור מיד אחרי ההרשמה (אישור כפול), ואחר כך שולח לנרשמים שאישרו את התחזית האישית שלהם פעם אחת בכל מזל של הירח; כבוי עד שמגדירים `LANDING_WELCOME` / ‏`LANDING_UPDATES` | ✅ |

האתר **חינמי ופתוח**. אין חשבונות משתמש או תשלומים (ראו סעיף 8). ההתחברות היחידה היא לעמוד הניהול המוגן
בסיסמה (2.5).

## 2. תהליכי עבודה של המשתמש

### 2.1 Tertiary I ו-II (העמוד הראשי)

1. המשתמש פותח את העמוד הראשי. תאריך הלידה ותאריך הפרוגרסיה ממולאים מראש בתאריך של היום, שעת הלידה
   ב-12:00, והמקום במיקום הנוכחי של המשתמש אם הדפדפן מאפשר זאת.
2. המשתמש מזין תאריך לידה, שעת לידה ומקום לידה, ובוחר תאריך פרוגרסיה.
   - סמל מזל השמש מופיע ליד תאריך הלידה בזמן ההקלדה.
   - יש לבחור את המקום מתוך הצעות החיפוש.
3. המשתמש לוחץ על **Calculate Tertiary Progressions**.
4. האתר מציג סיכום (אזור זמן, הפרש מ-UTC בזמן הלידה, זמן הלידה המקומי וב-UTC, ימים שחלפו), ואחריו
   שתי תוצאות: הירח של **Tertiary I** והירח של **Tertiary II**. בכל אחת מוצגים המזל, המעלה עם
   הדקות והשניות, ו"תאריך המפה המתקדמת" שעבורו בוצע החישוב.
5. המשתמש **לוחץ על שורת הירח** כדי לראות את טקסט התחזית של אותה תוצאה.
6. **סרטון התחזית** ✅: כשלטקסט של התוצאה יש סרטון (שהועלה ב-`/admin/tertiary1-forecasts` או
   ב-`/admin/tertiary2-forecasts`, ‏2.8), הוא מוצג מתחת לטקסט, ריבועי, עם תמונת הפוסטר; הוא אינו מתנגן מעצמו.
   ‏`/forecast/tertiary1` ו-`/forecast/tertiary2` מחזירים אותו בשדה `video` (`null` כשאין סרטון, או כשאי אפשר
   לקרוא את R2; הטקסט מוצג בכל מקרה).

### 2.2 פרוגרסיה סקנדרית

1. המשתמש לוחץ על **Secondary Progression** בעמוד הראשי.
2. הטופס זהה לטופס של העמוד הראשי וממולא מראש באותו אופן.
3. המשתמש לוחץ על **Calculate Secondary Progression**.
4. האתר מציג סיכום (אזור זמן, זמן הלידה המקומי וב-UTC, תאריך הפרוגרסיה, הגיל בשנים), את המזל
   והמעלה של הירח המתקדם, ו**טקסט התחזית מופיע אוטומטית**, ללא לחיצה נוספת.
5. **סרטון התחזית** ✅: כשלטקסט יש סרטון (שהועלה ב-`/admin/secondary-forecasts`, ‏2.8), הוא מוצג מתחת לטקסט,
   כמו ב-2.1 סעיף 6. ‏`/forecast/secondary` מחזיר אותו בשדה `video`.

### 2.3 ירח בטרנזיט

1. המשתמש לוחץ על **Moon of Transit** בעמוד הראשי.
2. בפתיחה, העמוד ממלא את התאריך והשעה הנוכחיים, מזהה את המיקום הנוכחי ו**מחשב מיד**. תאריך הלידה
   ממולא מראש בתאריך של לפני 30 שנה.
3. המשתמש יכול לשנות את המיקום (חיפוש, או "Use current location"), את התאריך והשעה, ואת תאריך
   הלידה (אפשר גם למחוק אותו).
4. האתר מציג:
   - את המזל שבו הירח נמצא עכשיו, עם התאריך והשעה שבהם נכנס למזל ושבהם יצא ממנו;
   - טבלה של המזל הנוכחי ו-11 המזלות הבאים, עם התחלה, סוף ומשך לכל אחד;
   - כשהוזן תאריך לידה, את **הבית** שבו נמצא הירח בכל תקופה, בספירה ממזל השמש של המשתמש.
5. המשתמש לוחץ על **Forecast** בשורה כלשהי כדי לראות את טקסט התחזית שלה. תחזיות דורשות תאריך
   לידה; בלעדיו הכפתורים מושבתים.

### 2.4 עמוד הנחיתה של ירח בטרנזיט (`/lp/moon`) ✅

עמוד נפרד, בעברית בלבד ומימין לשמאל, עם עיצוב משלו, שמיועד להיפתח ממודעות. העמוד הראשי מקשר אליו גם דרך הכפתור **✦ Landing Page**.

1. המבקר מגיע, ו**סרטון פתיחה** מתנגן במרכז המסך: הסרטון הכללי עם התגית `lp-moon-intro` ‏(2.10) כשהמנהל שמר
   כזה — גרסת ה-9:16 שלו במסך שגבוה יותר מרוחבו, אחרת 16:9, אחרת ריבועי, אחרת הצורה שקיימת — והטקסט שלו מוצג
   מתחתיו; אחרת הקובץ המובנה `media/videos/Intro_for_secondary_moon.mp4`.
   הסרטון ממתין על הפריים הראשון מאחורי כפתור גדול **▶ לצפייה בסרטון**; הקשה אחת מנגנת אותו **עם קול**.
   (דפדפנים לעולם אינם מאפשרים לסרטון להתחיל עם קול לפני שהמבקר נגע בעמוד, ולכן ההקשה הזו הכרחית.)
   כפתור מאפשר **לדלג** לטופס, וכפתור השתקה מופיע כשהסרטון מתנגן. מסך הפתיחה תופס בדיוק את גובה החלון (ללא גלילה אנכית).
2. כשהסרטון מסתיים (או כשמדלגים עליו, או כשהוא לא נטען), הוא **הופך לגלגל מזלות** וטופס מבקש את
   **תאריך הלידה**.
3. המבקר לוחץ על **גלו את התחזית האישית שלי**. הגלגל **מסתובב כ-4.5 שניות** ונעצר כשמזל השמש של המבקר מתחת למחוג.
4. מיד אחרי הסיבוב (בלי צורך במייל), הגלגל הופך ל**סרטון התחזית**. כרטיס התחזית מציג את הסמל של **מזל השמש**
   של המבקר (המזל שמופיע בכותרת), וסיכום קצר מציין באיזה מזל הירח נמצא
   עכשיו, באיזה בית זה עבור המבקר, ואת טווח הזמן.
5. מופיעה **הרשמה אופציונלית במייל** (בטלפון מיד מתחת לסרטון; במסכים רחבים מתחת לסיכום התחזית, לצד הסרטון,
   כך שכל השלב נכנס במסך אחד ללא גלילה) עם הכותרת "רוצים לקבל עדכון כשהתחזית משתנה? השאירו אימייל",
   שדה המייל, תיבת ההסכמה לדיוור, הכפתור **שלחו לי עדכונים** והודעת הפרטיות. אחרי מייל תקין הכותרת והטופס
   מוחלפים בהודעה "כמעט סיימנו: שלחנו מייל אישור לכתובת ‹כתובת›…" (לחצו על הכפתור שבמייל כדי להתחיל לקבל
   עדכונים; אם לא הגיע, בדקו בספאם או בקידומי מכירות) ובכפתור **שינוי כתובת המייל**, שמציג שוב את הטופס
   כשהכתובת כבר בתוכו. העדכונים מתחילים רק אחרי אישור הכתובת (אישור כפול, 5.8 סעיף 9). כשידוע שהכתובת אושרה
   (דרך הקישור האישי, סעיף 10), התיבה מציגה "נעדכן אתכם במייל ‹כתובת› כשהתחזית משתנה". כתובת שהשתנתה נשמרת כשורה חדשה; הכתובת הקודמת נשארת. (השלב הקודם עם התמונה של ירון, שדרש מייל לפני התחזית, הוסר.)
6. **טקסט התחזית לא מוצג אוטומטית.** הכפתור **הצגת התחזית בטקסט** פותח אותו בחלון קופץ.
7. **בדיקה לתאריך לידה אחר** מחזיר לשלב 2.
8. **זכירה במכשיר הזה** ✅: אחרי תחזית, תאריך הלידה נשמר בדפדפן של המבקר (`localStorage`, מפתח
   `lpMoonVisitor`), ואחרי הרשמה גם המייל. בביקור הבא שדה התאריך מתחיל בתאריך השמור, ותיבת ההרשמה מציגה מיד
   את ההודעה שלה: "בדקו את תיבת הדואר" כל עוד לא ידוע שהכתובת אושרה, ואחרת "נעדכן אתכם במייל ‹כתובת› כשהתחזית
   משתנה". הערה מתחת לטופס התאריך מציינת שהתאריך נשמר בדפדפן בלבד.
   **שכחו אותי במכשיר הזה**, שמוצג כשיש משהו שמור, מוחק אותו. דבר מזה אינו נשלח לשרת. אם הדפדפן חוסם אחסון,
   העמוד פשוט לא זוכר.
9. **מכשיר אחר** ✅: מכשיר שאינו זוכר את המבקר מציג את טופס ההרשמה כרגיל. הזנת כתובת שכבר רשומה ומאושרת מציגה
   את אותה הודעה, אינה מוסיפה שורה שנייה, אינה שולחת מייל ו**אינה** משנה את מזל השמש השמור או את ההסכמה (ראו 7).
   כתובת שעדיין ממתינה לאישור מקבלת שוב את מייל האישור (לכל היותר פעם ב-30 דקות).
   העמוד לעולם אינו אומר "כבר רשומים", כך שאיש אינו יכול לגלות אם כתובת נמצאת ברשימה.
10. **קישור אישי מהמייל** ✅: הקישור "לתחזית באתר" בכל מייל עדכון (והכפתור בעמוד שמוצג אחרי האישור) הוא
   `/lp/moon#s=<id>.<code>`,
   כשהקוד הוא HMAC של מזהה השורה עם `UNSUBSCRIBE_SECRET` (חתום למטרה זו בלבד, כך שאי אפשר להסיר בעזרתו, וקוד
   הסרה אינו פותח אותו). הקוד נמצא בחלק שאחרי `#`, שדפדפנים לעולם אינם שולחים לשרת; סקריפט בראש העמוד מסיר אותו
   מהכתובת לפני ש-Google Analytics והפיקסל של Meta נטענים. העמוד שולח אותו ל-`POST /lp/moon/visit` (קריאה בלבד),
   שמחזיר את הכתובת, את המצב (`active` = אושר ומקבל עדכונים, `pending` = טרם אושר, `unsubscribed`), מזל השמש
   השמור והתחזית הנוכחית. אז העמוד מדלג על הפתיח, מסובב את הגלגל למזל השמש, מציג את התחזית והסרטון, ואם המבקר
   פעיל – מציג "נעדכן אתכם במייל ‹כתובת›…" (אם ממתין לאישור – את ההודעה "בדקו את תיבת הדואר") וזוכר את הכתובת
   במכשיר הזה; אם הוא הסיר את עצמו, הטופס מוצג עם הכתובת ממולאת. קישור שגוי: העמוד מתחיל כרגיל.

### 2.5 ניהול נמעני מיילים לבדיקה (`/admin/recipients`) ✅

עמוד באנגלית לבעל האתר, לבדיקת המיילים המתוזמנים (5.7). הוא מוגן בהתחברות HTTP Basic: משתמש `ADMIN_USER`
(ברירת מחדל `admin`) וסיסמה `ADMIN_PASSWORD`. בלי `ADMIN_PASSWORD` העמוד מושבת. העמוד הראשי מקשר אליו בכפתור **⚙ Admin** (מבקר ללא סיסמה מקבל את חלון ההתחברות).
העמוד מבקש ממנועי חיפוש לא לאנדקס אותו.

1. **הוספה או עריכה** של נמען: מייל, שם פרטי ושם משפחה, תאריך לידה, שעת לידה (מקומית, ברירת מחדל 12:00),
   מקום לידה (רשות, נבחר מאותו חיפוש מקומות כמו בשאר העמודים), אזור זמן, שעות שליחה (`HH:MM` מקומי,
   מופרדות בפסיקים), ימי שליחה (שני–ראשון), שפה (`he`/`en`), הסכמה לדיוור ופעיל.
   תאריך הלידה מוקלד בפורמט `dd/mm/yyyy` או נבחר מלוח שנה, כמו בשאר העמודים, ומזל השמש מוצג לידו. אזור הזמן
   נבחר מרשימה של כל אזורי הזמן, מקובצים לפי אזור, עם הפרש השעות הנוכחי מ-UTC. טבלת הנמענים מציגה כל תאריך
   ושעת לידה עם מזל השמש, ואת מקום הלידה עם הקואורדינטות. שעת ומקום הלידה נשמרים לסוגי תחזית עתידיים; המיילים
   עדיין אינם משתמשים בהם (מזל השמש עדיין נלקח ב-12:00 UTC, כמו בעמוד הנחיתה).
2. **Send** שולח מיד את התחזית הנוכחית לנמען אחד. השליחה נרשמת ביומן עם הטריגר `manual` ו**אינה** משנה
   את `last_run` או את התזמון.
3. **Delete** מוחק נמען; שורות היומן שלו נשמרות.
4. **יומן השליחות** מציג את 200 הניסיונות האחרונים עם סטטוס, מזל הירח, בית, קבוצה, נושא, מזהה ההודעה אצל
   ספק המייל ושגיאה.

### 2.6 ניהול הנרשמים בעמוד הנחיתה (`/admin/subscribers`) ✅

עמוד באנגלית לבעל האתר, עם אותה התחברות ואותן הגנות כמו ב-2.5 (שני העמודים מקשרים זה לזה). הוא מציג את
`tbl_landing_emails` ואת `tbl_landing_email_log` (5.8).

1. **שורת מצב:** הערכים הנוכחיים של `LANDING_UPDATES`, ‏`LANDING_WELCOME` (מייל האישור), ‏`EMAIL_DRY_RUN`, האם `UNSUBSCRIBE_SECRET`
   מוגדר, ומפתח תקופת הירח הנוכחית.
2. **סינון** לפי חלק מהמייל; מסנן את שתי הטבלאות.
3. **טבלת הנרשמים:** מזהה, מייל, מזל שמש, עדכונים פעילים או לא, אישור (מועד האישור, או "not yet" עם מועד מייל
   האישור האחרון), הסכמה, מועד ההסרה, מפתח העדכון האחרון (מסומן
   "current" כשהוא התקופה הנוכחית), מספר השליחות המוצלחות, השליחה האחרונה, מועד היצירה.
4. **עריכה:** מייל, מזל שמש (או ללא, מה שעוצר את המיילים), מפתח העדכון האחרון (`YYYY-MM-DDTHH:MMZ` או ריק, עם
   קיצורים לתקופה הנוכחית / due now / ריק), עדכונים פעילים, מאושר (סימון מאשר את הכתובת בלי הקישור שבמייל; ביטול
   הסימון עוצר את העדכונים עד לאישור) והסכמה לדיוור. כיבוי העדכונים ממלא את `unsubscribed_at`;
   הדלקתם מנקה אותו. כיבוי/הדלקה של העדכונים נרשמים ביומן כ-`unsubscribed`/`resubscribed` עם ההערה `admin`, ושינויים
   אחרים כ-`admin_edit` עם מה שהשתנה.
5. **Make due:** מגדיר את `last_update_key` לערך ישן, כך שמשימת ה-Cron שולחת את העדכון הנוכחי בריצה הבאה (אם
   `LANDING_UPDATES` הוא `dry_run`/`on`, בין 08:00 ל-21:00 שעון ישראל). נרשם כ-`admin_edit`.
6. **Send now:** שולח מיד את מייל העדכון הנוכחי (הרצה יבשה כאשר `EMAIL_DRY_RUN=1`), בלי לשנות את `last_update_key`.
7. **Send confirmation** (רק לנרשם פעיל שטרם אישר): שולח מיד שוב את מייל האישור, בלי מגבלת 30 הדקות (הרצה יבשה
   כאשר `EMAIL_DRY_RUN=1`).
8. **Delete:** מוחק את הנרשם; שורות היומן שלו נשמרות, ושורת `admin_edit` מתעדת את המחיקה.
9. **יומן המיילים:** 200 השורות האחרונות: זמן, נרשם, סטטוס, הערה, מפתח תקופה, מזל הירח והשמש, בית, קבוצה, נושא,
   מזהה הודעה, שגיאה.

### 2.7 ניהול תחזיות הירח בטרנזיט (`/admin/moon-forecasts`) ✅

עמוד באנגלית לבעל האתר, עם אותה התחברות ואותן הגנות כמו ב-2.5 (עמודי הניהול מקשרים זה לזה). הוא מציג כל שורה
של `tbl_moon_of_transit_daily_forecasts` (בית 1–12 × קבוצת תחזית), מקובצות לפי בית, עם קישורי קפיצה לכל בית.

1. **סרטון:** אותו סרטון שעמוד הנחיתה מציג לאותו בית + קבוצה (`moon_forecast_videos`, לפי 5.6): קובץ
   ה-1:1 עם תמונת הפוסטר, וקישורים לקובצי ה-1:1 וה-9:16. כשאין קובץ לבית, מוצג סרטון הדגמה עם התגית
   "demo video"; "video v1" פירושו שהקבוצה משתמשת בגרסה 1.
2. **טקסט:** טקסט התחזית מ-`tbl_moon_of_transit_daily_forecasts_texts`, בתיבה ניתנת לעריכה בעברית (מימין לשמאל).
   **Save** (או Ctrl+S) שומר מיד, דרך ה-`forecast_id` של אותו בית + קבוצה; אם שורת הטקסט חסרה, היא נוצרת.
   ירידות השורה נשמרות; רווחים בתחילת הטקסט ובסופו מוסרים. טקסט ריק נדחה (כדי שלא יימחק טקסט בטעות);
   לכל היותר 20,000 תווים.
3. **Undo changes** מחזיר את הטקסט השמור האחרון. כרטיסים עם שינויים שלא נשמרו מסומנים במסגרת, הבית שלהם מסומן
   בשורת הקפיצה, והדפדפן מזהיר לפני יציאה מהעמוד.
4. טקסט שנשמר משמש מיד את עמוד הנחיתה, את `/forecast/moon-transit` ואת המיילים. העריכות אינן נרשמות ביומן ואין
   היסטוריה של טקסטים קודמים.
5. **Upload square video (vG)** ✅ בכל כרטיס: בעל האתר בוחר את קובץ ה-1:1 הגולמי; אחרי אישור הוא נשמר בשם
   `house-HH-vG-square.mp4` + פוסטר `.jpg`, כאשר G = הקבוצה של הכרטיס (קובץ קיים באותו שם מוחלף). השלבים:
   - הדפדפן שולח את הקובץ בחלקים של 4MB ‏(`POST /admin/video/chunk`, משותף עם 2.8), כך שאף בקשה אינה גדולה
     או ארוכה (אין מגבלת גודל בקשה של Cloudflare ואין timeout של ה-worker); חלק שנכשל נשלח שוב. עד 2GB.
   - `POST /admin/moon-forecasts/video/finish` מפעיל עבודת רקע אחת בשרת: הסרטון נדחס בדיוק כמו ב-
     `prepare_moon_videos.py` ‏(`moon_video.py`: ‏720×720, H.264 CRF 28 "slow", ‏AAC 96k, התחלה מהירה;
     `MOON_VIDEO_FFMPEG_THREADS`, ברירת מחדל 2), נלקח פוסטר מהשנייה הראשונה, ושני הקבצים מועלים ל-bucket
     ב-Cloudflare R2 (הפוסטר קודם). ffmpeg מגיע מהחבילה `imageio-ffmpeg`
     (גרסה עדכנית, שקודמת לכל ffmpeg שב-PATH של השרת, שהוא גרסה ישנה 4.4).
   - העמוד בודק את `GET /admin/video/status/<id>` (משותף עם 2.8) ומציג פס התקדמות
     (העלאה ← דחיסה % ← שמירה ב-R2); בסיום הכרטיס מנגן את הסרטון החדש.
   - רק סרטון אחד מעובד בכל פעם, בעמוד זה וב-2.8 יחד; סרטון נוסף נדחה עד שהראשון מסתיים. עבודה בלי עדכון 20 דקות (למשל אחרי
     הפעלה מחדש של השרת) מדווחת כעצרה. הקבצים הזמניים נמחקים בסוף העבודה; שאריות בנות יותר מיום נמחקות.
   - כפתור ההעלאה כבוי, עם הסיבה, כשחסרה הגדרת `R2_*`, ‏`MOON_VIDEO_BASE_URL` או ffmpeg. ההעלאות אינן נרשמות
     ביומן; הקובץ שהוחלף אינו נשמר.
6. **Delete video** ✅ מופיע רק בכרטיס שיש לו סרטון בגרסה שלו (גרסה = קבוצה). אחרי אישור,
   `POST /admin/moon-forecasts/video/delete` מוחק מ-R2 את כל הקבצים של אותו בית + גרסה: קובצי `.mp4` הריבועי
   והאנכי ותמונות הפוסטר `.jpg` שלהם. הכרטיס מציג אז את מה שעמוד הנחיתה מציג כעת: סרטון v1, או סרטון דוגמה אם
   נמחק v1 עצמו (מחיקת v1 משפיעה על כל קבוצה של אותו בית שאין לה סרטון משלה). נדחה בזמן שסרטון לאותו כרטיס
   בהעלאה. לא נרשם ביומן; אי אפשר לבטל.
7. **תוויות "עודכן לאחרונה"** ✅ (שעון ישראל, dd/mm/yyyy hh:mm):
   - **סרטון:** זמן ההעלאה של הקובץ ב-R2 (זמן השינוי האחרון שלו). כרטיס שמציג סרטון של גרסה אחרת מציין
     זאת ("Shared v1 video, updated: …").
   - **טקסט:** `updated_at` בטבלה `tbl_moon_of_transit_daily_forecasts_texts`, שמקבל `now()` בלחיצה על **Save**.
     טקסטים שנשמרו לאחרונה לפני הוספת העמודה (22/12/2026) מוצגים כ-"not recorded". לפני שהעמודה קיימת העמוד
     עובד בלי תאריכי טקסט.
8. **Record video (vG)** ✅ בכל כרטיס (וגם בעמודי 2.8): מצלם סרטון חדש במצלמה של המחשב הנייד או של הטלפון,
   בדפדפן (`static/admin/recorder.js` + ‏`recorder-fx.js` + ‏`.css`, משותפים לארבעת העמודים), עם טלפרומפטר, רקע,
   מיתוג, קיצור וניקוי קול.
   - **מצלמה:** מתחיל במצלמה הקדמית (מצלמת הרשת של הנייד / מצלמת הסלפי של הטלפון); **Switch camera** מופיע
     כשיש יותר ממצלמה אחת. התצוגה של המצלמה הקדמית מוצגת כמראה; ההקלטה לא. **Mute** מקליט בלי קול; בלי מיקרופון
     (או כשההרשאה למיקרופון נדחתה) הסרטון מוקלט בלי קול. המצלמה דורשת HTTPS (או localhost); כשאין תמיכה
     במצלמה, או כשההרשאה נדחתה, החלון מציין זאת, ו-**Upload square video** עדיין עובד.
   - **ריבוע:** כשרקע או מיתוג כלשהו פעילים, הריבוע שבמרכז כל תמונת מצלמה מצויר על קנבס 720×720
     (`recorder-fx.js`) והקנבס הזה הוא שמוקלט, כך שהתצוגה מראה בדיוק את מה שנשמר. כשהכול כבוי, או בדפדפן שאינו
     יכול להקליט קנבס, תמונת המצלמה (16:9 / 4:3) מוקלטת כמו שהיא והתצוגה מראה את הריבוע שבמרכז. בשני המקרים השרת
     חותך את הריבוע שבמרכז (`moon_video.compress(fit="crop")`; צילום מקנבס כבר ריבועי). קבצים שמועלים נשארים עם
     הפסים השחורים (`fit="pad"`).
   - **רקע** ✅ (חלק "Background"): **None** (החדר; ברירת המחדל והגיבוי), **Blur** טשטוש החדר (עוצמה 1–10),
     **Image** (חמש דוגמאות מצוירות: שמי לילה, זוהר ירח, סגול, שחר, גלגל המזלות, או תמונה משלך, שנחתכת לריבוע
     ונשמרת בדפדפן הזה, localStorage ‏`astroAdminBg`), **Green screen** (בד ירוק או כחול אמיתי מאחוריך: הצבע
     מוסר לפי סף סבילות, שאריות הצבע בשוליים מנוקות, ובמקומו התמונה שנבחרה). Blur ו-Image מפרידים את האדם מהרקע
     בעזרת ה-selfie segmenter של MediaPipe ‏(`static/admin/vendor/mediapipe/`, ‏Apache 2.0, כ-14MB, נטען בפעם
     הראשונה שבוחרים רקע כזה; **Record** ממתין עד שהוא מוכן). **Edge softness** ‏0–10. אם ההפרדה לא מצליחה
     לעלות, העמוד מציין זאת והחדר מוצג כמו שהוא. במכשירים איטיים ההפרדה רצה כל פריים שני, ומסך הירוק בגודל נמוך
     יותר.
   - **מיתוג** ✅ (חלק "Branding"), כל חלק עם הפעלה/כיבוי: **Logo** (פעיל כברירת מחדל; לוגו הסהר של האתר
     `static/favicon.svg`, או לוגו משלך דרך **Replace logo**, נשמר ב-localStorage ‏`astroAdminLogo`; פינה וגודל
     6–30%), **Site address** (טקסט, ברירת מחדל `astrooutlook.com`, בתחתית), **Title** (פס כותרת בשליש התחתון
     ל-2–15 השניות הראשונות, ואז נמוג; הטקסט ממולא מראש — ירח: "הירח בבית ה-N", עמודי הטקסטים: שם השיטה — והוא
     לצילום הזה בלבד). המיתוג מצויר בתוך הסרטון ולעולם אינו מוצג כמראה.
   - **הקלטה:** **Record** ← ספירה לאחור 3-2-1 ← הקלטה; מוצג שעון; נעצרת מעצמה ב-3:00. אחר כך הצילום מתנגן עם
     **Trim** (מחוונים להתחלה ולסוף, **Play trimmed**), **Accept and upload**, **Retake** ו-**Download** (שומר
     את הצילום כפי שהוקלט במכשיר). הדפדפן מקליט WebM ‏(Chrome, ‏Android, ‏Firefox) או MP4 ‏(Safari, ‏iPhone)
     בכ-2.5Mbit/s; ‏ffmpeg קורא את שניהם. המצלמה כבויה בזמן הצפייה בצילום וכשהחלון נסגר.
   - **טלפרומפטר:** פס שקוף למחצה מעל החלק העליון של התצוגה (קרוב לעדשה) מציג את הטקסט של הכרטיס (הטקסט שבתיבה
     של הכרטיס, גם שינויים שלא נשמרו). **Edit text** משנה אותו לצילום הזה בלבד; טקסט התחזית אינו נשמר ואינו
     משתנה. הגלילה מתחילה עם ההקלטה; הקשה עוצרת / ממשיכה אותה (ההקלטה נמשכת); גרירה או גלגלת העכבר מזיזות אותו.
     הגדרות: הפעלה/כיבוי, מהירות 1–10 (‏0.1–1 שורות בשנייה, אפשר לשנות גם בזמן ההקלטה), גודל טקסט 18–60px, סימון
     שורת קריאה; נשמרות בדפדפן הזה (localStorage ‏`astroAdminPrompter`). הטקסט הוא חלק מהעמוד בלבד ולעולם אינו
     מופיע בסרטון.
   - **עזרים** ✅ (חלק "More"), כל אחד עם הפעלה/כיבוי: **Framing guide** (אליפסת פנים, קו עיניים ושלישים מעל
     התצוגה), **Mic level meter** (עם "No sound from the microphone" אחרי 4 שניות של שקט כשלא מושתק),
     **Sound clean-up** (פעיל כברירת מחדל). מקשים במחשב: **Space** הקלטה / עצירה (מבטל את הספירה לאחור, מנגן /
     עוצר את הצילום בצפייה), **↑ ↓** מהירות הטקסט, **P** עצירת הטקסט, **Esc** סגירה. המדריך, המד וההתראה הם חלק
     מהעמוד בלבד. כל ההגדרות האלה נשמרות ב-localStorage ‏`astroAdminPrompter`.
   - **Accept and upload** שואל את אותה שאלת אישור החלפה כמו בהעלאה, סוגר את החלון ושולח את ההקלטה באותם שלבים
     כמו בסעיף 5 (חלקים, finish, סטטוס), עם `recorded: true` (חיתוך המרכז), אורכה בשניות (`duration`, לאחוזי
     ההתקדמות כשהקובץ אינו מציין אותו), `trim_start` / ‏`trim_end` כשקוצר (ffmpeg שומר רק את החלק הזה, בחיתוך
     מדויק) ו-`clean_audio` כש-Sound clean-up פעיל ויש בצילום קול (ffmpeg ‏`moon_video.CLEAN_AUDIO`: מסנן רעשים
     נמוכים מתחת ל-80Hz, הפחתת רעש, עוצמה של ‎-16 LUFS, ואחר כך פריסת ערוצים קבועה, מונו/סטריאו, שגרסאות ffmpeg ישנות צריכות). השרת מקבל את האפשרויות האלה רק להקלטות
     (`recording_options`).
   - סגירת החלון (✕ או Esc) או יציאה מהעמוד בזמן הקלטה, או עם צילום שעוד לא אושר, שואלת "Discard recording?".

### 2.8 ניהול תחזיות Tertiary I, ‏Tertiary II, הסקנדרית והשמש המתקדמת ✅

ארבעה עמודים באנגלית לבעל האתר, עם אותה התחברות ואותן הגנות כמו ב-2.5, באותו סגנון כמו 2.7:
`/admin/tertiary1-forecasts`, ‏`/admin/tertiary2-forecasts`, ‏`/admin/secondary-forecasts`
ו-`/admin/progressed-sun-forecasts`. הם עמוד אחד
(`templates/admin_text_forecasts.html`) עם רשומת הגדרות לכל שיטה (`TEXT_TECHNIQUES` ב-`app.py`).
בכל שיטה 360 השורות של מזל × מעלה חולקות פחות טקסטים (סעיף 6), ולכן **כל כרטיס הוא טקסט אחד**
(`forecast_id` של טבלת הטקסטים), ולא מזל + מעלה אחד. כל כרטיס תופס שורה שלמה.

| | Tertiary I | Tertiary II | סקנדרית | שמש מתקדמת |
|---|---|---|---|---|
| טבלת הטקסטים | `tbl_tertiary1_forecasts_texts` ‏(29) | `tbl_tertiary2_forecasts_texts` ‏(36) | `tbl_secondary_progression_forecasts_texts` ‏(27) | `tbl_progressed_sun_forecasts_texts` ‏(27) |
| קיבוץ הכרטיסים | Cardinal / Fixed / Mutable | לפי מזל (3 כרטיסים לכל מזל: 0°–9°, ‏10°–19°, ‏20°–29°) | Cardinal / Fixed / Mutable | Cardinal / Fixed / Mutable |
| תיקיית הסרטונים ב-R2 | `tertiary1/` | `tertiary2/` | `secondary/` | `progressed_sun/` |
| היכן מוצג הסרטון | העמוד הראשי, מתחת ל-Tertiary I | העמוד הראשי, מתחת ל-Tertiary II | עמוד הפרוגרסיה הסקנדרית | עמוד השמש המתקדמת |
| `updated_at` נוסף על ידי | `docs/sql/2026-12-24_tertiary1_texts_updated_at.sql` | `docs/sql/2026-12-24_tertiary2_secondary_texts_updated_at.sql` | אותו קובץ | `docs/sql/2026-12-29_progressed_sun_forecasts.sql` (יוצר את הטבלאות) |

סעיפים 1–6 להלן מתארים את Tertiary I; שאר העמודים פועלים באותו אופן עם הערכים שבטבלה.
עמוד השמש המתקדמת דורש שקובץ ה-SQL שלו יורץ: עד אז הוא לא נפתח (הטבלאות לא קיימות).
בסקנדרית, טקסט 6 משמש את המזלות הקרדינליים (6°, ‏15°, ‏24°) ואת המזלות המשתנים ב-0°, ולכן הוא מוצג תחת
Cardinal עם התגית **Mixed** (הנתונים נשארים כמו שהם). עד שקובץ ה-SQL של עמוד מורץ, העמוד מציין זאת ואינו
מציג תאריכי טקסט.

1. **קיבוץ:** הכרטיסים מקובצים לפי המזלות שמשתמשים בהם: **Cardinal** (טלה, סרטן, מאזניים, גדי: טקסטים 1–9),
   **Fixed** (שור, אריה, עקרב, דלי: ‏10–19), **Mutable** (תאומים, בתולה, קשת, דגים: ‏20–29), עם קישורי קפיצה.
   הקיבוץ מחושב מהנתונים ואינו קבוע בקוד (טקסט שמשמש מזלות מיותר מקבוצה אחת יוצג תחת "Mixed", וטקסט שאף מזל
   אינו משתמש בו תחת "Unused").
2. **Used by:** בכל כרטיס מפורטים המזלות והמעלות שמשתמשים בטקסט, למשל "Aries, Cancer, Libra, Capricorn: 1°,
   10°, 19°, 28°", וכמה תוצאות זה. תיבת **Find** בשורת הקפיצה מקבלת מזל + מעלה וגוללת אל הכרטיס של הטקסט
   שלהם.
3. **טקסט:** תיבה ניתנת לעריכה בעברית (מימין לשמאל). **Save** (או Ctrl+S) מעדכן את אותו `forecast_id`
   ב-`tbl_tertiary1_forecasts_texts`, והשינוי מופיע מיד בעמוד הראשי **בכל מזל + מעלה שמפורטים בכרטיס**. רק
   שורות טקסט קיימות מתעדכנות: העמוד לעולם אינו יוצר טקסטים ואינו משנה איזה מזל + מעלה משתמש באיזה טקסט.
   אותם כללים כמו ב-2.7: ירידות שורה נשמרות, רווחים בקצוות מוסרים, טקסט ריק נדחה, לכל היותר 20,000 תווים;
   **Undo changes**, סימון כרטיסים שלא נשמרו, אזהרה לפני יציאה. לא נרשם ביומן; אין היסטוריה של טקסטים קודמים.
4. **Upload square video** ✅: אותם שלבים כמו ב-2.7 סעיף 5 (חלקים של 4MB, דחיסה בשרת ל-720×720, פוסטר, R2, פס
   התקדמות, סרטון אחד בכל פעם בשני העמודים יחד). הקובץ נשמר בשם `tertiary1/text-NN-square.mp4` + פוסטר `.jpg`
   (NN = ‏forecast_id, שתי ספרות), באותו bucket ובאותה תיקייה כמו סרטוני הירח; קובץ קיים באותו שם מוחלף.
   משתמשים רק בצורה הריבועית. סיום: `POST /admin/tertiary1-forecasts/video/finish`. **Record video** ✅ פועל
   כמו ב-2.7 סעיף 8 (מצלמה + טלפרומפטר עם הטקסט של הכרטיס, אותו נתיב finish).
5. **Delete video** ✅ מופיע רק בכרטיס שיש לו סרטון. אחרי אישור, `POST /admin/tertiary1-forecasts/video/delete`
   מוחק מ-R2 את קובצי ה-`.mp4` וה-`.jpg` שלו (וגם קובץ אנכי, אם נשמר אי פעם). העמוד הראשי מציג אז את התחזית
   בלי סרטון. נדחה בזמן שסרטון לאותו כרטיס בהעלאה. לא נרשם ביומן; אי אפשר לבטל.
6. **תוויות "עודכן לאחרונה"** ✅ (שעון ישראל): סרטון = זמן ההעלאה של הקובץ ב-R2; טקסט = `updated_at`
   בטבלה `tbl_tertiary1_forecasts_texts`, שמקבל `now()` בלחיצה על **Save** (נוסף על ידי
   `docs/sql/2026-12-24_tertiary1_texts_updated_at.sql`; לפני שהוא מורץ העמוד עובד בלי תאריכי טקסט, וטקסטים
   שלא נשמרו מאז מוצגים כ-"not recorded").

### 2.9 שמש מתקדמת ✅

1. המשתמש לוחץ על **Progressed Sun** בעמוד הראשי (`/progressed-sun`).
2. הטופס זהה לעמוד הפרוגרסיה הסקנדרית (2.2) וממולא מראש באותו אופן.
3. המשתמש לוחץ על **Calculate Progressed Sun**.
4. האתר מציג סיכום (אזור זמן, לידה בשעון מקומי/UTC, תאריך הפרוגרסיה, גיל בשנים), את המזל והמעלה של השמש
   המתקדמת, ואת **התאריכים של המעלה הזו**: מתי השמש המתקדמת נכנסה למעלה השלמה הנוכחית ומתי תגיע למעלה הבאה
   (בערך שנה ביניהם; תאריכים מקומיים במקום הלידה; "before birth" כשהאדם נולד בתוך אותה מעלה).
5. **טקסט התחזית מופיע אוטומטית** (`/forecast/progressed-sun`), לפי מזל + מעלה שלמה (סעיף 6).
   ❌ 27 הטקסטים הם **טקסטים זמניים** ("טקסט זמני — שמש מתקדמת, קבוצה N, טקסט M…") עד שהטקסטים האמיתיים ייכתבו
   ב-`/admin/progressed-sun-forecasts` ‏(2.8).
6. **סרטון התחזית** ✅: כמו ב-2.2 סעיף 5, מ-`/admin/progressed-sun-forecasts`.
7. עד שמריצים את `docs/sql/2026-12-29_progressed_sun_forecasts.sql`, החישוב עובד ואזור התחזית מציג
   "Progressed Sun forecasts are not available yet."

### 2.10 ניהול סרטונים כלליים (`/admin/general-videos`) ✅

סרטונים שאינם תחזיות (פתיח, הסברים, …), שהקוד מוצא לפי **תגית**.

1. **הוספת סרטון**: **תגית** (1–60 אותיות אנגליות קטנות, ספרות ומקפים בודדים, למשל `lp-moon-intro`; אותיות גדולות
   נשמרות כקטנות), **צורה** — ריבועי 1:1 ‏(720×720), ‏9:16 ‏(720×1280) או 16:9 ‏(1280×720) — ו**טקסט** אופציונלי
   (עד 2,000 תווים) שמוצג מתחת לסרטון. לתגית יכול להיות **סרטון אחד לכל צורה**; רשומה שנייה עם אותה תגית + צורה
   נדחית. טבלה מציגה את התגיות שהקוד משתמש בהן (כרגע רק `lp-moon-intro`) והאם יש לכל אחת סרטון.
2. כל רשומה היא כרטיס: הסרטון בצורה שלו, שם הקובץ וזמן ההעלאה, **Upload video**, ‏**Record video**, והתגית, הצורה
   והטקסט לעריכה עם **Save** / ‏**Undo changes** / ‏**Delete**. אפשר לשנות את הצורה רק כל עוד אין לרשומה סרטון (גם
   השרת מסרב).
3. **Upload video** ✅: אותה העלאה בחלקים, דחיסה בשרת (ffmpeg, ‏H.264 CRF 28, לגודל של הצורה), פוסטר וכלל "סרטון אחד
   בכל פעם" כמו ב-2.7 סעיף 5. קובץ שהועלה נכנס בשלמותו לצורה (פסים שחורים אם צריך). נשמר ב-R2 בשם
   `general/video-<id>-<shape>.mp4` + ‏`.jpg`, לפי ה-id של השורה, כך שאפשר לשנות את התגית. כשהוא נשמר מתעדכן
   `video_updated_at`; הוא גם ה-`?v=` של הכתובת, כך שסרטון שהוחלף לעולם אינו מוגש ממטמון. הדחיסה ממשיכה בשרת גם
   כשהעמוד נסגר או נטען מחדש: עמוד שנטען מחדש מציג בכרטיס את העבודה שרצה ועוקב אחריה עד הסוף, והעלאה חדשה לאותה
   רשומה בזמן שהיא רצה נדחית עם "An earlier upload of this video … is still being processed" ועוקבת אחרי העבודה הקיימת.
4. **Record video** ✅: המקליט של 2.7 סעיף 8 בצורה של הרשומה — התצוגה המקדימה, קנבס האפקטים (רקע, מיתוג) וקווי
   המסגור מקבלים את הצורה; הטקסט של הרשומה הוא טקסט הטלפרומפטר. הקלטה נחתכת מהמרכז לצורה.
5. **Delete** ✅ (אחרי אישור): מוחק מ-R2 את הסרטון והפוסטר, ואז את השורה. נדחה כל עוד הסרטון שלה בעיבוד.
6. **שימוש בקוד** ✅: ‏`general_video(tag, prefer=("portrait", "square", "landscape"))` מחזיר
   `{shape, url, poster, caption}` או None; ‏`general_videos(tag)` מחזיר את כל הצורות השמורות. שתיהן זמינות גם
   בתבניות. מוחזרות רק רשומות עם סרטון שמור. תוצאת חיפוש נשמרת 60 שניות בכל worker של השרת (שינוי בעמוד הניהול מנקה
   אותה באותו worker), כך שהעמודים מציגים שינוי תוך דקה. אם הטבלה חסרה או שאי אפשר לקרוא את מסד הנתונים, החיפוש אינו
   מחזיר דבר והעמוד משתמש בברירת המחדל שלו.
7. עד שמריצים את `docs/sql/2026-12-29_general_videos.sql`, העמוד מציין זאת וההוספה כבויה.

## 3. קלט נדרש מהמשתמש

| קלט | Tertiary I/II | סקנדרית, שמש מתקדמת | ירח בטרנזיט | פורמט וכללים |
|---|---|---|---|---|
| תאריך לידה | חובה | חובה | — | `dd/mm/yyyy` |
| שעת לידה | חובה | חובה | — | שעה מקומית במקום הלידה, `HH:MM` |
| מקום לידה | חובה | חובה | — | יש לבחור מתוך רשימת החיפוש |
| תאריך פרוגרסיה | חובה | חובה | — | `dd/mm/yyyy`; לא לפני תאריך הלידה |
| מיקום | — | — | חובה | המיקום הנוכחי או מקום שנבחר מרשימת החיפוש |
| תאריך ושעה | — | — | חובה | `dd/mm/yyyy` ו-`HH:MM`, בשעון המקומי של המיקום |
| תאריך לידה | — | — | אופציונלי | `dd/mm/yyyy`; נדרש לבתים ולתחזיות |

בעמוד הנחיתה (`/lp/moon`) הקלט שונה:

| קלט | חובה | פורמט וכללים |
|---|---|---|
| תאריך לידה | כן | `dd/mm/yyyy`, בהקלדה או בבחירה מחלון לוח שנה. השדה מתחיל כשהוא מלא בתאריך של 30 שנה לפני היום (המבקר יכול לשנות אותו), והחלון נפתח על התאריך הזה אם השדה נמחק; תאריך אמיתי, מ-1900, לא בעתיד |
| מייל | לא (הרשמה אופציונלית מתחת לסרטון התחזית) | פורמט כתובת רגיל, עד 254 תווים. נשמר בטבלה `tbl_landing_emails` (ראו סעיף 7) |
| הסכמה לדיוור | לא | תיבת סימון, לא מסומנת כברירת מחדל. נשמרת עם המייל (ראו סעיף 7) |
| תאריך, שעה, מיקום | לא נשאלים | נעשה שימוש ברגע הנוכחי; אזור הזמן של הדפדפן משמש רק להצגת השעות |

- **אי אפשר להזין את שעת הפרוגרסיה**; היא תמיד 12:00 בשעון המקומי. ❓ ראו סעיף 9.
- המיקום משמש **רק לקביעת אזור הזמן**. הוא אינו משנה את מיקום הירח.
- **חיפוש מקום** ✅ (`static/places.js`; בכל עמוד עם שדה מקום): **הדפדפן של המבקר** פונה ל-Photon ישירות, כי שירותי
  החיפוש הציבוריים דוחים את השרת של האתר (Nominatim עונה HTTP 629 ו-Photon לא מתחבר מ-Render). לכן הטקסט המוקלד
  וכתובת המבקר מגיעים ל-Photon ‏(komoot). אם אי אפשר להגיע ל-Photon, מנסים את `/geocode` ו-`/reverse-geocode`
  של השרת (אותם כללים). Photon ‏(`photon.komoot.io`, נתוני
  OpenStreetMap, מיועד לחיפוש תוך כדי הקלדה), מקומות בלבד (ערים, יישובים, אזורים, מחוזות, מדינות), עד 6 תוצאות בלי
  שמות כפולים, באנגלית. **עברית** ✅: חיפוש עם אותיות עבריות מקבל את השם המקומי של כל מקום, שבישראל הוא בעברית
  ("הרצ" ← "הרצליה, מחוז תל אביב, ישראל"); ❌ מקומות בחו"ל לא נמצאים לפי שמם העברי ("לונדון" לא מוצא את לונדון),
  כי ל-Photon אין שמות בעברית. התיבה והרשימה עוקבות אחרי כיוון ההקלדה. **מקומות בחו"ל בעברית** ✅ (כש-`LOCATIONIQ_API_KEY`
  מוגדר ב-Render): חיפוש בעברית עובר קודם דרך השרת (`/geocode?source=locationiq`) להשלמה האוטומטית של LocationIQ (נתוני
  OpenStreetMap, ששומרים שמות בעברית: "לונדון" ← לונדון), עם בקשה לשמות בעברית; נשמרים רק מקומות (יישובים, ערים,
  אזורים, מדינות). המפתח נשאר בשרת (התוכנית החינמית לא מאפשרת להגביל אותו לאתר). כשהרשימה הגיעה מ-LocationIQ, בסופה
  מופיע "Search by LocationIQ.com" (דרישה של התוכנית החינמית, 5,000 בקשות ביום). בלי המפתח, או כש-LocationIQ לא מוצא
  דבר או נכשל, משתמשים ב-Photon כמו למעלה. אם Photon נכשל, מנסים את Nominatim ‏(OpenStreetMap); השירות החינמי של Nominatim אוסר השלמה
  אוטומטית וחוסם כתובות של שרתים משותפים, ולכן הוא רק גיבוי. אם שניהם נכשלים הרשימה נשארת סגורה (השרת מחזיר 503
  ורושם ביומן את התשובה שקיבל). הגיבוי של Nominatim עונה לחיפוש בעברית בעברית.

## 4. שיטות החישוב האסטרולוגיות הנתמכות

**בסיס משותף (לכל השיטות) ✅**

- **גוף שמימי:** מחושב רק הירח. השמש משמשת רק למציאת מזל השמש של המשתמש.
- **גלגל המזלות:** טרופי, כלומר המזלות נמדדים מנקודת השוויון האביבית של אותו תאריך. גלגל מזלות
  סידרי אינו נתמך.
- **נקודת מבט:** גאוצנטרית, ממרכז כדור הארץ.
- **זמנים:** כל התאריכים והשעות הם לפי השעון המקומי של המקום שהוזן, ומומרים ל-UTC לצורך החישוב.
  שעון קיץ נלקח בחשבון:
  - שעה שמופיעה פעמיים (חזרה לשעון חורף) נחשבת לשעון חורף;
  - שעה שאינה קיימת (מעבר לשעון קיץ) מוזזת שעה אחת קדימה.

| שיטה | כלל | סטטוס |
|---|---|---|
| Tertiary I | יום אחד אחרי הלידה = חודש סידרי אחד (27.321661 ימים) של חיים | ✅ ❓ |
| Tertiary II (פרוגרסיה מינורית) | חודש סידרי אחד אחרי הלידה = שנה אחת (365.24219 ימים) של חיים | ✅ ❓ |
| פרוגרסיה סקנדרית | יום אחד אחרי הלידה = שנה אחת של חיים | ✅ ❓ |
| שמש מתקדמת | פרוגרסיה סקנדרית (יום אחד אחרי הלידה = שנה אחת של חיים), על השמש | ✅ |
| ירח בטרנזיט | מיקום הירח האמיתי כעת, ובתים של מזל שלם ממזל השמש | ✅ |
| כוכבי לכת אחרים, אופק עולה, קודקודי בתים, היבטים | — | ❌ |

## 5. זרימה לוגית מפורטת

### 5.1 Tertiary I ✅

1. ממירים את רגע הלידה (תאריך + שעה) ואת תאריך הפרוגרסיה (ב-12:00) ל-UTC, לפי אזור הזמן של מקום הלידה.
2. `elapsed_days` = פרוגרסיה − לידה. אם הערך שלילי ← שגיאה "Progression date must be after birth date".
3. הרגע המתקדם = לידה + `elapsed_days / 27.321661` ימים.
   לדוגמה: בגיל 36.5, כ-13,340 ימי חיים נותנים כ-488 ימים אחרי הלידה.
4. מחשבים את המיקום הטרופי של הירח באותו רגע: מזל, מעלה, דקות ושניות.
5. מציגים את התוצאה. לחיצה על השורה שולפת את התחזית לפי מזל + מעלה שלמה (סעיף 6).

❓ אורך החודש הוא החודש **הסידרי** (27.32 ימים). יש אסכולות שמשתמשות בחודש הסינודי (29.53 ימים)
עבור Tertiary I. יש לאשר מה הכוונה.

### 5.2 Tertiary II ✅

1. אותה המרה ואותו `elapsed_days` כמו ב-Tertiary I.
2. הגיל בשנים = `elapsed_days / 365.24219`.
3. הרגע המתקדם = לידה + גיל × 27.321661 ימים.
   לדוגמה: בגיל 36.5, כ-997 ימים אחרי הלידה.
4. מחשבים את מיקום הירח ומציגים אותו. לחיצה על השורה שולפת את התחזית לפי מזל + מעלה שלמה.

❓ העמוד והקוד קוראים לשיטה "פרוגרסיה מינורית"; הערה בקוד מתארת אותה גם כ"היפוך של Tertiary I",
מה שאינו נכון מתמטית. יש לאשר שנוסחת הפרוגרסיה המינורית היא ההגדרה הרצויה ל-Tertiary II.

### 5.3 פרוגרסיה סקנדרית ✅

1. אותה המרה ואותו `elapsed_days`.
2. הגיל בשנים = `elapsed_days / 365.24219`.
3. הרגע המתקדם = לידה + הגיל ב**ימים**.
   לדוגמה: בגיל 36.5, כ-36.5 ימים אחרי הלידה.
4. מחשבים את מיקום הירח, מציגים אותו, ו**שולפים אוטומטית** את התחזית לפי מזל + מעלה שלמה.

❓ הבקשה המקורית ליכולת הזו הזכירה "PCA". יושמה שיטת יום-לשנה הסטנדרטית. יש לאשר שזו הכוונה.

### 5.4 ‏"Journaly" ❌ ❓

**לא קיימת יכולת בשם "Journaly"** (או journal או יומן) בקוד, בתבניות או במסד הנתונים.

היכולת הקרובה ביותר שמיושמת היא **ירח בטרנזיט**, שהתחזיות שלה מגיעות מהטבלה
`tbl_moon_of_transit_daily_forecasts`, כלומר תחזית "יומית"; "journalier" בצרפתית פירושו "יומי".
הלוגיקה שלה מתוארת בסעיף 5.5. ❓ יש לאשר האם "Journaly" מתייחס לירח בטרנזיט או ליכולת שעדיין
מתוכננת.

### 5.5 ירח בטרנזיט ✅

1. לוקחים את התאריך והשעה המקומיים שנבחרו וממירים אותם ל-UTC לפי אזור הזמן של המיקום.
2. מוצאים את המזל שבו הירח נמצא באותו רגע.
3. מוצאים מתי הירח **נכנס** למזל הזה ומתי **ייצא** ממנו, בדיוק של דקה בתצוגה.
4. חוזרים על כך עבור 11 המזלות הבאים, מחזור ירח מלא של כ-27 ימים. כל תקופה נמשכת בדרך כלל
   כ-2–2.5 ימים.
5. אם הוזן תאריך לידה:
   - **מזל השמש** = המזל של השמש באותו תאריך, בשעה 12:00 UTC.
   - **הבית** של כל תקופה = מספר המזלות ממזל השמש עד מזל הירח, כשהמזל של השמש עצמו הוא הבית
     הראשון (בתים של מזל שלם ממזל השמש).
     לדוגמה: שמש בטלה וירח בבתולה ← בית 6.
6. **קבוצת התחזית** של כל תקופה:
   - אם התאריך והשעה שנבחרו **לפני נקודת האמצע** של התקופה ← **קבוצה 1** (המחצית הראשונה);
   - אחרת ← **קבוצה 2** (המחצית השנייה).
   - כל תקופה שאחרי התקופה הנוכחית מתחילה אחרי הזמן שנבחר, ולכן היא **תמיד מקבלת קבוצה 1**. ❓
7. לחיצה על **Forecast** שולפת את הטקסט לפי בית + קבוצה (סעיף 6).

### 5.6 עמוד הנחיתה של ירח בטרנזיט ✅

1. **שלב המזל** (`POST /lp/moon/sign`): תאריך הלידה נותן את מזל השמש (אותו כלל כמו ב-5.5, ב-12:00
   UTC). הגלגל נעצר על המזל הזה.
2. **שלב התחזית** (`POST /lp/moon/forecast`), נשלח בזמן שהגלגל מסתובב; נדרש רק תאריך הלידה:
   - מזל הירח נלקח עבור **הרגע הנוכחי** (שעון השרת). אין צורך במיקום, כי מזל הירח ברגע נתון זהה
     בכל מקום.
   - **הבית** ו**קבוצת התחזית** נקבעים בדיוק לפי הכללים של 5.5 (בתים של מזל שלם ממזל השמש; קבוצה 1
     לפני נקודת האמצע של טווח הזמן של המזל הנוכחי, קבוצה 2 אחריה).
   - טקסט התחזית נשלף לפי בית + קבוצה, כמו בעמוד הירח בטרנזיט.
   - אזור הזמן של הדפדפן נשלח רק כדי לעצב את שעות ההתחלה והסיום. אם הוא לא ידוע או לא תקין, נעשה
     שימוש ב-`Asia/Jerusalem`.
3. **סרטון התחזית:** ✅ סרטון אחד לכל **בית + גרסה**, כאשר הגרסה = קבוצת התחזית (קבוצה 1 ← גרסה 1,
   קבוצה 2 ← גרסה 2). כל סרטון קיים בשתי צורות: **1:1** (`square`) מוצג בכל המסכים, כולל טלפונים,
   ו-**9:16** (`portrait`) משמש רק אם אין קובץ ריבועי. קובצי ה-9:16 הנוכחיים מכילים תמונה ברוחב 16:9 בין פסים
   שחורים, ובטלפון הם מילאו את המסך ודחפו את כרטיס התחזית מחוץ לתצוגה. בטלפונים, אחרי סרטון הפתיחה כותרת
   העמוד מוסתרת, והגלגל והסרטון מוקטנים כך שהסרטון נראה במלואו. שמות הקבצים:
   `house-01-v1-square.mp4`, `house-01-v1-portrait.mp4` … `house-12-v2-portrait.mp4`, ולכל אחד תמונת
   פוסטר `.jpg` באותו שם.
   - **היכן הקבצים נמצאים:** ב-bucket ציבורי ב-Cloudflare R2; ‏`MOON_VIDEO_BASE_URL` הוא הכתובת הציבורית שלו
     (בתוספת התיקייה, אם יש). כשהוא לא מוגדר, השרת מחפש בתיקייה `media/videos/moon/`.
   - **אילו גרסאות קיימות (עם הגדרות R2):** כשמוגדרים `R2_ACCOUNT_ID`, ‏`R2_ACCESS_KEY_ID`,
     `R2_SECRET_ACCESS_KEY` ו-`R2_BUCKET` (ו-`R2_VIDEO_PREFIX` אופציונלי = תיקייה ב-bucket), השרת קורא את רשימת
     קובצי `house-*` ב-bucket (נשמרת 60 שניות בכל worker) ומחליט **לכל בית בנפרד**: הגרסה של הקבוצה אם יש
     אותה לבית, אחרת גרסה 1, אחרת סרטון דוגמה. לכל כתובת מתווסף `?v=<זמן ההעלאה>`, כך שסרטון שהוחלף לא מוגש
     מזיכרון מטמון. אם קריאת הרשימה נכשלת, נשמרת הרשימה התקינה האחרונה; רשימה ריקה (כנראה bucket או תיקייה
     שגויים) נזנחת וחל הכלל הבא.
   - **אילו גרסאות קיימות (בלי הגדרות R2):** משתנה הסביבה `MOON_VIDEO_VERSIONS` (ברירת מחדל `1`). קבוצה שהגרסה שלה לא
     מופיעה מקבלת את גרסה 1. **כרגע קיימת רק גרסה 1**; יש לשנות ל-`1,2` אחרי העלאת סרטוני גרסה 2.
   - **גיבוי:** כשאין כתובת בסיס ואין קבצים מקומיים לאותו בית, מוצג סרטון דוגמה אקראי
     (`media/videos/video_demo_*.mp4`). אם סרטון לא נטען, העמוד מודיע שהסרטון אינו זמין; טקסט התחזית
     נשאר זמין לקריאה.
   - אפשר להעלות סרטון ריבועי בודד מ-`/admin/moon-forecasts` ‏(2.7 סעיף 5), והוא נדחס באותו אופן.
   - `prepare_moon_videos.py <input> <output>` דוחס את הקבצים המיוצאים (720px, H.264, התחלה מהירה),
     משנה את שמם לפי השיטה הזו, יוצר את הפוסטרים ומדווח על בית או צורה חסרים.
4. אם מסד הנתונים אינו זמין, הסרטון והסיכום עדיין מוצגים, והחלון הקופץ מודיע שהטקסט אינו זמין כרגע.
5. **שלב ההרשמה במייל** (`POST /lp/moon/subscribe`), אופציונלי, מהטופס שמתחת לסרטון התחזית: המייל נבדק,
   והמייל, בחירת ההסכמה ו**מזל השמש** נשמרים בטבלה `tbl_landing_emails` (סעיף 7). העמוד שולח את תאריך הלידה
   עם ההרשמה; השרת משתמש בו רק כדי לחשב את מזל השמש ואינו שומר אותו. לאחר מכן נשלח מייל אישור אם הכתובת טרם
   אושרה (5.8 סעיף 9). התשובה זהה בכל המקרים. אם השמירה נכשלת, המבקר עדיין רואה את אותה הודעה, והכשל נרשם
   ביומן ללא הכתובת.
6. **שלב הקישור האישי** (`POST /lp/moon/visit`), רק כשהעמוד נפתח מקישור במייל (2.4 סעיף 10): בודק את הקוד
   החתום ומחזיר את כתובת הנרשם, המצב (פעיל / ממתין לאישור / הוסר), מזל השמש ואותם נתוני תחזית כמו בשלב 4,
   מחושבים ממזל השמש השמור. קריאה בלבד; קוד שגוי מחזיר 404.
7. **שלב האישור** (`/lp/moon/confirm/<id>/<token>`), מהכפתור שבמייל האישור (5.8 סעיף 9).

**מערכת עיצוב** (`static/landing/ds.css`, `static/landing/ds.js`): כל שדות עמוד הנחיתה משתמשים באותן
מחלקות (`ds-field`, `ds-input`, `ds-btn`…) ובאותם כללי בדיקה, שמוגדרים על השדה עצמו
(`data-ds-rules="required date"` / `"required email"`). הודעות השגיאה בעברית, מופיעות מתחת לשדה ומוקראות
לקוראי מסך.

**נגישות ומובייל:** `lang="he" dir="rtl"`; שדות עם תוויות, ורמזים ושגיאות מקושרים אליהם; פוקוס המקלדת
עובר לכותרת של כל שלב חדש; כפתור דילוג על סרטון הפתיחה; החלון הקופץ הוא חלון מודאלי מובנה (Esc סוגר
אותו); האנימציות מצומצמות כשהמבקר ביקש תנועה מופחתת; אזורי מגע בגודל 44px לפחות; הפריסה עובדת מרוחב
320px; שדות הקלט בגודל 16px כדי למנוע הגדלה ב-iOS. במסכים ברוחב 900px ומעלה הגלגל או הסרטון מוצגים
לצד חלונית השלב, כך שאף שלב לא דורש גלילה אנכית בגובהי מסך מחשב נפוצים; בטלפונים, השלבים שאחרי הפתיחה
עשויים לגלול. שדות תאריך עם `data-ds-picker="date"` מקבלים כפתור לוח שנה שפותח את חלון התאריך של הדפדפן.
❌ לסרטונים עדיין אין כתוביות.

### 5.7 מיילים מתוזמנים של ירח בטרנזיט (בדיקה) ✅

`send_emails.py` רץ כ-**Render Cron Job כל 5 דקות** (`*/5 * * * *`, ב-UTC). בכל ריצה:

1. נקראות השורות ה**פעילות** בטבלה `tbl_test_recipients`.
2. לכל נמען נמצא **מועד השליחה האחרון שהגיע**: שעת שליחה ביום שליחה, באזור הזמן של הנמען, שכבר עברה אבל
   **לא לפני יותר משעה**, ומאוחרת מ-`last_run`. נבדקים גם המועדים של אתמול, כך שמועד ממש לפני חצות עדיין
   נשלח. ריצה שמתחילה באיחור של כמה דקות עדיין שולחת; מועד שהוחמץ ביותר משעה (למשל בזמן תקלה) מדולג, כך
   שלעולם לא נשלחת תחזית ישנה.
3. המועד **נתפס** על ידי עדכון `last_run` לזמן הנוכחי, רק אם ריצה אחרת לא עשתה זאת כבר. זה קורה **לפני**
   השליחה, כך שאותו מועד לעולם לא נשלח פעמיים, גם אם ריצה קורסת אחרי השליחה.
4. נבנה המייל. **`forecast_type` מתעלמים ממנו כרגע: כל הנמענים מקבלים ירח בטרנזיט**, לפי אותם כללים של עמוד
   הנחיתה (5.6): מזל הירח ברגע הנוכחי, מזל השמש מתאריך הלידה, בית וקבוצה כמו ב-5.5, והטקסט מהטבלה
   `tbl_moon_of_transit_daily_forecasts`. זמני ההתחלה והסיום מוצגים באזור הזמן של הנמען. `language` קובע את
   הנוסח שמסביב לטקסט (`he` מימין לשמאל, `en`); טקסט התחזית עצמו הוא תמיד הטקסט העברי ממסד הנתונים.
5. המייל נשלח דרך ה-API של **Brevo** ‏(`BREVO_API_KEY`; שולח `EMAIL_FROM`, כתובת שאומתה ב-Brevo, עם השם
   `EMAIL_FROM_NAME`, ברירת מחדל "Astro Forecast"). השולח הוא `forecast@astrooutlook.com`; הדומיין
   `astrooutlook.com` מאומת ב-Brevo ‏(DKIM, ‏DMARC), ומעקב הקישורים של Brevo משתמש בתת-הדומיין הממותג
   `em.astrooutlook.com`.
6. לכל ניסיון נכתבת שורה אחת ב-`tbl_test_email_log`: ‏`sent`, ‏`failed` (עם השגיאה) או `dry_run`.

`EMAIL_DRY_RUN=1` (או `--dry-run`) מבצע הכול חוץ מהשליחה עצמה. `--check` רק מדפיס מי צריך לקבל מייל ואינו
משנה דבר. הריצה מסתיימת עם קוד שגיאה כשאחת השליחות נכשלת, כך ש-Render מסמן את הריצה ככושלת.
`marketing_consent` נשמר אבל עדיין אינו משפיע על השליחה. הזמנים נשמרים במסד הנתונים ב-UTC.

### 5.8 מיילי עדכון תחזית לנרשמים בעמוד הנחיתה ✅

אותה ריצת Cron ‏(`send_emails.py`) מריצה אחר כך משימה שנייה ועצמאית, שנשלטת על ידי **`LANDING_UPDATES`**:
`off` (ברירת מחדל, לא קורה דבר), `dry_run` (הכול חוץ מהשליחה, נרשם כ-`dry_run`) או `on`.

1. **נמענים:** כל שורה ב-`tbl_landing_emails` שבה `updates_active` אמת, הכתובת **אושרה** (`confirmed_at`
   מלא, סעיף 9) ו-`sun_sign` ידוע, **בין אם
   `marketing_consent` מסומן ובין אם לא** (הם ביקשו עדכונים כשנרשמו; המיילים כוללים רק את התחזית, ללא הצעות).
   שורות שנשמרו לפני שנוספה העמודה `sun_sign` מדולגות.
2. **מתי:** פעם אחת בכל **מזל של הירח** (בערך כל 2.5 ימים), לא במעבר הקבוצה באמצע המזל. מיילים נשלחים רק בין
   **08:00 ל-21:00 שעון ישראל**; שינוי בלילה ממתין ל-08:00.
3. **איזה עדכון:** ‏`last_update_key` שומר את תחילת תקופת המזל של הירח שנשלחה לאחרונה (UTC, ברמת הדקה).
   תחילה שמורה בטווח של שעה מהתחילה הנוכחית נחשבת לאותה תקופה (התחילה מחושבת בדיוק של כשנייה, ולכן שתי ריצות
   עשויות להיות שונות מעט). **ההרשמה** מגדירה אותו לתקופה הנוכחית (לנרשם חדש, או לנרשם שחוזר אחרי הסרה; הרשמה
   חוזרת שומרת אותו), ו**האישור** מגדיר אותו לתקופה שבאותו רגע, כך שהעדכון הראשון מגיע עם המזל הבא גם כשהמזל
   מתחלף בלילה. שורה ללא ערך (שנשמרה לפני כן)
   רק מסומנת, בלי מייל.
4. **תפיסה לפני שליחה:** ‏`last_update_key` עובר לתקופה החדשה רק אם אף ריצה אחרת לא העבירה אותו קודם, כך
   שמזל של הירח לעולם אינו נשלח פעמיים.
5. **תוכן (בעברית):** נושא "הירח עבר למזל ‹ירח› – התחזית שלכם, בני מזל ‹שמש›"; איזה בית זה עבור הנרשם ועד מתי
   (שעון ישראל); טקסט התחזית לפי בית + קבוצה ברגע השליחה (כללי 5.5); הקישור האישי ל-`/lp/moon` (2.4 סעיף 10); וקישור הסרה. נשלח
   דרך Brevo כמו ב-5.7, עם הכותרות `List-Unsubscribe` ו-`List-Unsubscribe-Post` (הסרה בלחיצה אחת).
6. **יומן:** שורה אחת לכל ניסיון בטבלה `tbl_landing_email_log`. גם שינויים במינוי נרשמים שם (`update_key` ריק):
   `unsubscribed` (הערה `link` לכפתור האישור, `one-click` להסרה מתוכנת הדואר, `admin`), ‏`resubscribed` (הערה
   `sign-up; awaiting confirmation` כשכתובת שהוסרה נרשמת שוב בעמוד, או `admin`), ‏`confirmed` (הערה `link`)
   ו-`admin_edit` ‏(2.6; גם אישור ידני של מנהל). רק שינוי אמיתי נרשם; לחיצה שנייה על ההסרה או על האישור לא מוסיפה
   דבר. כשל ברישום שורת היומן לעולם אינו מבטל או חוסם את השינוי.
7. **הסרה** (`/lp/moon/unsubscribe/<id>/<token>`): הטוקן הוא HMAC של מזהה השורה עם `UNSUBSCRIBE_SECRET`, כך
   שאי אפשר לנחש קישור או לשנות אותו לאדם אחר. פתיחת הקישור מציגה כפתור אישור (סורקי דואר פותחים קישורים, ולכן
   פתיחה לבדה לא משנה דבר); האישור, או הסרה בלחיצה אחת מתוכנת הדואר, מגדירים את `updates_active` כשקר וממלאים
   את `unsubscribed_at`. הרשמה מחדש בעמוד מחזירה את `updates_active` לאמת אבל מנקה את `confirmed_at`: יש לאשר
   את הכתובת שוב (כך שאיש אחר אינו יכול לרשום אותה מחדש), והעדכונים מתחילים מחדש מהמזל הבא.
   כאשר `LANDING_UPDATES=on` ואין `UNSUBSCRIBE_SECRET`, המשימה לא שולחת דבר.
8. ‏`SITE_URL` (ברירת מחדל `https://astrooutlook.com`) הוא הבסיס של הקישורים במייל.
9. **מייל אישור (אישור כפול)** ✅: עדכונים נשלחים רק לכתובת שבעליה אישר אותה, כך שכתובת שמישהו אחר הקליד,
   בכוונה או בטעות, אינה מקבלת מיילים אוטומטיים.
   - **שליחה:** מיד אחרי ההרשמה ב-`/lp/moon`, **שירות האתר** (לא משימת ה-Cron) שולח אותו ברקע, כך שהעמוד אינו
     ממתין. נשלט על ידי **`LANDING_WELCOME`** בשירות האתר (השם נשאר מהתקופה שבה זה היה מייל ברוכים הבאים):
     `off` (ברירת מחדל; אז איש אינו יכול לאשר), `dry_run` או `on`; גם `EMAIL_DRY_RUN=1` הופך אותו להרצה יבשה.
     נשלח לכתובת חדשה, לכתובת שחוזרת אחרי הסרה, או לכתובת שעדיין לא אושרה, **לכל היותר פעם ב-30 דקות לכל
     כתובת** (`confirm_sent_at`), כך שאי אפשר להשתמש בטופס כדי להציף תיבת דואר של מישהו. כתובת מאושרת אינה
     מקבלת דבר. נשלח בכל שעה, ורק כשמזל השמש ידוע. נדרשים `UNSUBSCRIBE_SECRET` ו-`BREVO_API_KEY`/`EMAIL_FROM`
     בשירות האתר.
   - **תוכן (בעברית), ללא תחזית:** נושא "אשרו את ההרשמה לעדכוני תחזית הירח"; שהם ביקשו לקבל את תחזית הירח
     למזל השמש שלהם בכל פעם שהירח עובר מזל (בערך כל יומיים וחצי); כפתור **אישור ההרשמה** עם הקישור; "לא אתם
     ביקשתם? אפשר להתעלם מהמייל, לא נשלח אליכם עדכונים". ללא קישור או כותרות הסרה (זה מייל חד-פעמי, לא דיוור).
     נרשם ב-`tbl_landing_email_log` כמו עדכון, עם התקופה הנוכחית כ-`update_key`; מזוהה לפי הנושא.
   - **האישור** (`/lp/moon/confirm/<id>/<token>`, הטוקן הוא HMAC של מזהה השורה, חתום למטרה זו בלבד): פתיחת הקישור
     מציגה עמוד עם הכפתור **כן, אני רוצה לקבל עדכונים**; פתיחה לבדה לא משנה דבר, כי סורקי דואר פותחים קישורים.
     האישור ממלא את `confirmed_at`, מגדיר את `last_update_key` לתקופה הנוכחית ורושם `confirmed`. אז העמוד מודיע
     שההרשמה אושרה, עם כפתור לקישור התחזית האישי (2.4 סעיף 10). לחיצה שנייה מודיעה שההרשמה כבר אושרה; קישור של
     כתובת שהוסרה או נמחקה מאז מודיע שההרשמה אינה פעילה.
   - **נרשמים קיימים:** כל מי שנרשם לפני האישור הכפול סומן כמאושר
     (`docs/sql/2026-11-19_landing_confirmation.sql`).
   - ❌ אין מייל תזכורת ואין מחיקה אוטומטית של כתובות שלא אושרו.

✅ **דומיין משלנו:** האתר פועל בכתובת `https://astrooutlook.com` (דומיין מותאם ב-Render, ‏DNS ב-Cloudflare;
`www` מפנה אליו, ו-`tertiary-progression.onrender.com` עדיין עובד). המיילים נשלחים מ-`forecast@astrooutlook.com`,
דומיין מאומת ב-Brevo; דואר לכתובת זו מועבר דרך Cloudflare Email Routing. ❓ ראו סעיף 9.

### 5.9 שמש מתקדמת ✅

1. אותה המרה, אותו גיל ואותו רגע מתקדם כמו בפרוגרסיה הסקנדרית (5.3): לידה + הגיל ב**ימים**
   (פונקציה אחת, `secondary_progression` ב-`app.py`, עם `body=ephem.Sun`).
2. מחשבים את אורך האקליפטי של השמש ברגע הזה, מציגים אותו, ו**שולפים אוטומטית** את התחזית לפי מזל + מעלה שלמה.
3. **התאריכים של המעלה** (`progressed_sun_degree_period`): מחפשים באפמריס, קדימה ואחורה מהרגע המתקדם, מתי
   השמש בתחילת המעלה השלמה הנוכחית ומתי במעלה השלמה הבאה (בדיוק של שנייה), וממירים כל אחד לתאריך בחיים
   (לידה + ימי אפמריס × 365.24219). השמש אף פעם לא נסוגה ונעה כמעלה אחת ביום, ולכן מעלה נמשכת כשנה אחת של חיים
   (קצת יותר סביב היפוך הקיץ, קצת פחות סביב היפוך החורף).

## 6. מיפוי תוצאות החישוב לטקסטי תחזית ✅

לכל שיטה יש טבלת מיפוי וטבלת טקסטים. תוצאות רבות יכולות לחלוק את אותו טקסט.

| שיטה | מפתח השליפה | טבלת המיפוי | שורות | טקסטים שונים |
|---|---|---|---|---|
| Tertiary I | מזל הירח + מעלה שלמה | `tbl_tertiary1_forecasts` | ‏360 (12 × 30) | 29 |
| Tertiary II | מזל הירח + מעלה שלמה | `tbl_tertiary2_forecasts` | 360 | 36 |
| סקנדרית | מזל הירח + מעלה שלמה | `tbl_secondary_progression_forecasts` | 360 | 27 |
| שמש מתקדמת | מזל השמש + מעלה שלמה | `tbl_progressed_sun_forecasts` | 360 | 27 |
| ירח בטרנזיט | בית (1–12) + מחצית (1–2) | `tbl_moon_of_transit_daily_forecasts` | 24 | 24 |

כללים:

- **מעלה שלמה** פירושה שהמעלה נחתכת ולא מעוגלת. לדוגמה, ‏13°59′ משתמש במעלה 13.
- המזלות ממוספרים 1–12 לפי סדר המזלות: טלה = 1 … דגים = 12.
- **דפוס הנתונים של Tertiary II:** כל מזל מחולק לשלושה דקאנים (מעלות 0–9, ‏10–19 ו-20–29), עם טקסט
  אחד לכל דקאן. העמודה `tertiary` מכילה את מספר הדקאן, 1–3.
- **דפוס הנתונים של Tertiary I:** בתוך כל מזל, הטקסטים חוזרים במחזור של תשע מעלות. זה נובע מהנתונים,
  לא מהקוד.
- **דפוס הנתונים של השמש המתקדמת** (נקבע על ידי `docs/sql/2026-12-29_progressed_sun_forecasts.sql`; הקוד רק
  קורא את הטבלה): 3 קבוצות של 9 טקסטים, `forecast_id` = ‏(קבוצה − 1) × 9 + מספר הטקסט.
  קבוצה 1 = המזלות הקרדינליים (טלה, סרטן, מאזניים, גדי), טקסטים 1–9; קבוצה 2 = הקבועים (שור, אריה, עקרב, דלי),
  10–18; קבוצה 3 = המשתנים (תאומים, בתולה, קשת, דגים), 19–27. בכל קבוצה: מעלות 1, 10, 19, 28 = טקסט 1;
  ‏2, 11, 20, 29 = טקסט 2; ‏3, 12, 21 = טקסט 3; … 8, 17, 26 = טקסט 8; ‏9, 18, 27 = טקסט 9.
  **מעלה 0** שונה לפי הקבוצה: קבוצה 1 = טקסט 9, קבוצה 2 = טקסט 3, קבוצה 3 = טקסט 6.
- אם לא נמצאה שורה, המשתמש רואה "No forecast found for this sign and degree." (או "…for this house.").
- הטקסטים בעברית ומוצגים מימין לשמאל.

## 7. עבודה מול מסד הנתונים ✅

- **טקסטי התחזית לקריאה בלבד עבור המבקרים.** רק עמודי הניהול משנים אותם: `/admin/moon-forecasts` ‏(2.7) שומר
  טקסטים של הירח בטרנזיט, ועמודי הניהול של Tertiary I, ‏Tertiary II, הסקנדרית והשמש המתקדמת (2.8) מעדכנים טקסטים קיימים של
  שיטות אלה (הם לעולם אינם מוסיפים טקסטים ואינם משנים את המיפוי של מזל + מעלה). האתר
  אינו שומר דבר על החישובים של המשתמשים. תאריך הלידה אינו נשמר בשרת (עמוד הנחיתה שומר אותו רק בדפדפן של המבקר; ראו 2.4).
- **כתובות המייל מעמוד הנחיתה** ✅. כל כתובת תקינה נשמרת פעם אחת, באותיות
  קטנות, עם מועד ההזנה הראשון, בטבלה `tbl_landing_emails`, יחד עם **מזל השמש** של המבקר (`sun_sign`, לצורך
  מיילי העדכון האישיים שבסעיף 5.8; כל עוד הנרשם פעיל ומאושר, הרשמה מאוחרת יותר אינה משנה אותו, כך שהרשמה במכשיר
  אחר עם תאריך לידה של מישהו אחר אינה יכולה להחליף את התחזית שלו; הוא מתמלא אם חסר, ומוחלף בהרשמה כל עוד הכתובת
  לא אושרה או אחרי הסרה; NULL בשורות שנשמרו לפני שהעמודה נוספה). ‏`confirmed_at` מתמלא כשבעל הכתובת מאשר דרך מייל
  האישור (5.8 סעיף 9). הערך `marketing_consent` הופך לאמת רק אחרי שהמבקר
  מסמן את התיבה, ושליחה מאוחרת יותר ללא סימון אינה מבטלת אותו; שליחה עבור כתובת שכבר פעילה ומאושרת אינה משנה אותו
  (רק הרשמה של בעל הכתובת עצמו נחשבת). כתובות שנשמרו לפני שנוספה התיבה נשארות עם הערך שקר. עדכוני תחזית (5.8)
  נשלחים לכל נרשם פעיל ומאושר שמזל השמש שלו ידוע; דיוור (הצעות) מותר רק כאשר `marketing_consent` הוא אמת **וגם**
  הכתובת אושרה. ההסרה מהעדכונים אוטומטית דרך הקישור שבכל עדכון ✅ (`updates_active`, ‏`unsubscribed_at`); אין ביטול
  אוטומטי של ההסכמה לדיוור או מחיקה ❌; בקשות כאלה מגיעות לכתובת שב-`EMAIL_OF_CONSENT`, המוצגת בהודעה שבעמוד.
  ❓ ראו סעיף 9.
- **סרטונים כלליים** ✅: ‏`/admin/general-videos` ‏(2.10) מוסיף, עורך ומוחק שורות ב-`tbl_general_videos`, והעלאה
  מעדכנת את `video_updated_at`; ‏`/lp/moon` קורא ממנה כדי למצוא את סרטון הפתיחה שלו (התגית `lp-moon-intro`).
- **נמעני מיילים לבדיקה ויומן שליחות** ✅: עמוד הניהול (2.5) מוסיף, עורך ומוחק שורות ב-`tbl_test_recipients`.
  משימת ה-Cron ‏(5.7) מעדכנת את `last_run` ומוסיפה שורה ל-`tbl_test_email_log` בכל ניסיון.
- **מיילי עדכון** ✅: משימת ה-Cron ‏(5.8) מעדכנת את `last_update_key` ב-`tbl_landing_emails` ומוסיפה שורה
  ל-`tbl_landing_email_log` בכל ניסיון; ההרשמה מגדירה את `last_update_key`, ומייל האישור ממלא את `confirm_sent_at`
  ומוסיף גם הוא שורה ליומן; עמוד האישור ממלא את `confirmed_at` ואת `last_update_key` ורושם זאת ביומן; עמוד ההסרה מעדכן את `updates_active` ו-`unsubscribed_at` ורושם את השינוי ביומן; עמוד ניהול הנרשמים (2.6)
  עורך ומוחק שורות ב-`tbl_landing_emails` ורושם כל שינוי. אלה הטבלאות היחידות הנוספות שהאתר כותב אליהן.
- **הפיקסל של Meta** ✅: כאשר `META_PIXEL_ID` מוגדר, העמוד `/lp/moon` טוען את הפיקסל ושולח `PageView` בטעינה
  ו-`Lead` פעם אחת בכל ביקור אחרי הרשמה עם מייל תקין. התצורה האוטומטית כבויה, והמייל, תאריך הלידה והתחזית אינם נשלחים.
  בשאר העמודים אין פיקסל.
- **Google Analytics 4** ✅: כאשר `GA_MEASUREMENT_ID` מכיל מזהה GA4 תקין (`G-...`), כל עמודי האתר טוענים את תג
  GA, שסופר צפיות בעמודים ואירועי Enhanced measurement (גלילה, לחיצה על קישורים חיצוניים וכדומה). בנוסף האתר שולח
  `calculate_tertiary`, `calculate_moon_transit`, `calculate_secondary` ו-`calculate_progressed_sun` אחרי חישוב מוצלח, ו-`generate_lead` בעמוד
  `/lp/moon` פעם אחת בכל ביקור, יחד עם `Lead` של הפיקסל. אף אירוע אינו כולל את המייל, תאריך הלידה, המקום או
  התוצאות. אין באנר הסכמה לעוגיות ❌; ראו סעיף 9.
- **גישה** ✅: בכל הטבלאות מופעלת אבטחה ברמת השורה (RLS), ולתפקידי ה-API הציבורי של Supabase ‏(`anon`,
  `authenticated`) אין גישה. האתר מתחבר עם תפקיד מסד הנתונים שלו דרך `ASTRO_DB_URL`.
- מסד הנתונים: Supabase PostgreSQL. פרטי החיבור נלקחים ממשתנה הסביבה `ASTRO_DB_URL`.
  אם הוא חסר, התחזיות מציגות שגיאה, אבל החישובים ממשיכים לעבוד.
- טבלאות בשימוש: חמשת זוגות טבלאות המיפוי והטקסטים שבסעיף 6, `tbl_landing_emails`, `tbl_landing_email_log`, `tbl_test_recipients`,
  `tbl_test_email_log`, ‏`tbl_general_videos` ‏(2.10), ו-`tbl_signs` (שמות המזלות; משמשת רק את עמוד הבדיקה `/signs`).
- החישובים עצמם **אינם** משתמשים במסד הנתונים. רק טקסטי התחזית מגיעים ממנו.
- פרטי המבנה: `docs/database-schema.md`.

## 8. לוגיקת תחזיות חינמיות לעומת בתשלום ❌

**לא מיושם.** כל היכולות וכל התחזיות זמינות לכולם ללא התחברות. אין חשבונות משתמש, מנויים, טיפול
בתשלומים, הגבלות שימוש או טקסטי "פרימיום". אין טבלאות כאלה במסד הנתונים.

**קובצי מדיה:** התיקייה `media/` מוגשת בכתובת `/media/…`. עמוד הנחיתה משתמש בסרטון הפתיחה, בתמונה של
ירון, בסרטוני התחזית לפי בית או בסרטוני הדוגמה (סעיף 5.6) וב-`og_moon.png` כתמונת התצוגה המקדימה של הקישור (1200×630). קובצי האודיו
לדוגמה אינם בשימוש.

## 9. כללים עסקיים, בדיקות תקינות וחריגים

**בדיקות תקינות ✅**

| כלל | היכן | הודעה |
|---|---|---|
| יש לבחור מקום מתוך רשימת החיפוש | כל העמודים | "Please select a place from the autocomplete list." / "Please select a location from the list." |
| תאריכים בפורמט `dd/mm/yyyy` | כל העמודים | "Please enter dates as dd/mm/yyyy." |
| תאריך הפרוגרסיה לא לפני הלידה | טרשיארי, סקנדרית, שמש מתקדמת | "Progression date must be after birth date" |
| כל שדות החובה קיימים | כל החישובים | "Missing fields: …" |
| חייב להימצא אזור זמן למיקום | כל החישובים | "Could not determine timezone for this location" |
| תחזיות דורשות תאריך לידה | ירח בטרנזיט | כפתורי התחזית מושבתים: "Enter a date of birth to get forecasts" |
| מזל תקין; מעלה 0–29 | שליפות תחזית | "Unknown sign" / "Degree must be between 0 and 29" |
| בית 1–12; קבוצה 1 או 2 | תחזית ירח בטרנזיט | "House must be between 1 and 12" / "Forecast group must be 1 or 2" |
| המיקום הנוכחי אינו זמין | ירח בטרנזיט | "Current location unavailable — please type a location." |
| תאריך לידה חובה, `dd/mm/yyyy`, תאריך אמיתי, מ-1900, לא בעתיד | עמוד הנחיתה | "יש להזין תאריך לידה." / "יש להזין תאריך תקין…" / "תאריך הלידה לא יכול להיות בעתיד." (בשרת: "תאריך הלידה אינו תקין.") |
| מייל חובה, בפורמט תקין | עמוד הנחיתה | "יש להזין כתובת מייל." / "יש להזין כתובת מייל תקינה…" (בשרת: "כתובת המייל אינה תקינה.") |
| מייל תקין וייחודי; תאריך לידה `dd/mm/yyyy`, מ-1900, לא בעתיד; שעת לידה `HH:MM`; מקום לידה, אם הוזן, נבחר מהרשימה; אזור זמן מהרשימה; לפחות שעת שליחה אחת בפורמט `HH:MM` ויום שליחה אחד; שפה `he`/`en` | עמוד הניהול | "Invalid e-mail" / "This e-mail already exists" / "Invalid date of birth (use dd/mm/yyyy)" / "Date of birth must be between 1900 and today" / "Invalid birth time (use HH:MM)" / "Please select the place of birth from the list" / "Unknown timezone: …" / "Invalid run time: …" / "Choose at least one run day" |

**כללים עסקיים ✅**

- שעת הפרוגרסיה קבועה ל-**12:00** בשעון המקומי בעמודי הפרוגרסיה (הראשי, הסקנדרית, השמש המתקדמת).
- בעמוד הראשי, תאריכי המפה המתקדמת מוצגים ב-UTC (זמן הלידה מוצג גם בשעון מקומי וגם ב-UTC);
  כותרת המשנה אומרת "All times in UTC via birth-place timezone".
- ירח בטרנזיט מציג תמיד **12 תקופות**, החל מהתקופה שמכילה את הזמן שנבחר. התקופה הראשונה עשויה
  להתחיל בעבר.

**נושאים שדורשים הבהרה ❓**

1. **"Journaly"**: יכולת כזו לא קיימת; האם הכוונה לירח בטרנזיט (תחזיות יומיות)? (5.4)
2. **אורך החודש ב-Tertiary I**: נעשה שימוש בחודש סידרי (27.32 ימים); האם זו הכוונה? (5.1)
3. **ההגדרה של Tertiary II**: נעשה שימוש בנוסחת הפרוגרסיה המינורית; האם זו הכוונה? (5.2)
4. **פרוגרסיה סקנדרית ו-"PCA"**: למה התייחס "PCA"? (5.3)
5. **שעת פרוגרסיה קבועה ב-12:00**: האם המשתמשים צריכים להיות מסוגלים להזין אותה? היא יכולה להזיז את
   הירח המתקדם בעד כ-0.25° ב-Tertiary I וכ-0.5° ב-Tertiary II.
6. **תקופות עתידיות בירח בטרנזיט** משתמשות תמיד בקבוצת תחזית 1. מסד הנתונים מאפשר קבוצות עד 10,
   אבל קיימות רק 1–2. האם מתוכננות קבוצות נוספות?
7. **מזל השמש לפי תאריך לידה** נלקח ב-12:00 UTC. מי שנולד ביום שבו השמש מחליפה מזל עשוי לקבל את
   המזל הסמוך. האם לבקש גם שעת לידה?
8. **מעלה שלמה בחיתוך** משמשת בכל שליפות התחזית, ולא עיגול. יש לאשר.
9. **פרטיות בעמוד הנחיתה:** האם לשמור כתובות מייל ללא הסכמה לדיוור, והאם מותר להפעיל את הפיקסל ואת Google
   Analytics לפני שהמבקר קרא את ההודעה או הסכים לעוגיות (במיוחד עבור מבקרים מאירופה)? הנוסח דורש בדיקה משפטית. האם הכתובות יועברו לשירות דיוור?
10. **מיילים מתוזמנים:** נמעני הייצור הוחלטו (הנרשמים בעמוד הנחיתה, 5.8) וקישור ההסרה קיים,
    והדומיין השולח מאומת ב-Brevo. עדיין פתוח: עתיד מיילי הבדיקה (5.7) והכלל עבור `forecast_type`,
    וטקסטי תחזית באנגלית אם נמעני `en` אמורים לקבל אנגלית.

</div>
