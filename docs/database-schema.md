-- Security: every table below has row level security on, and anon/authenticated have no access.
-- The app reaches them through its own database role (ASTRO_DB_URL), not the Supabase API.

public.tbl_signs
  id        bigint       NOT NULL PRIMARY KEY
  sign_id   smallint     NOT NULL UNIQUE CHECK (sign_id BETWEEN 1 AND 12)
  sign_name varchar      NOT NULL

public.tbl_secondary_progression_forecasts
  id          bigint     NOT NULL PRIMARY KEY
  sign_id     smallint   NULL CHECK (sign_id BETWEEN 1 AND 12)
  degree      smallint   NULL CHECK (degree BETWEEN 0 AND 29)
  forecast_id integer    NULL

public.tbl_secondary_progression_forecasts_texts
  forecast_id   integer     NOT NULL PRIMARY KEY
  forecast_text text        NULL       -- edited on /admin/secondary-forecasts (UPDATE only)
  updated_at    timestamptz NULL       -- last save from /admin/secondary-forecasts
                                       -- (docs/sql/2026-12-24_tertiary2_secondary_texts_updated_at.sql)

public.tbl_progressed_sun_forecasts
  -- Progressed Sun sign + whole degree -> text (/progressed-sun). 360 rows, 27 texts; group by modality
  -- (cardinal 1-9, fixed 10-18, mutable 19-27). Created by docs/sql/2026-12-29_progressed_sun_forecasts.sql
  id          bigint     NOT NULL PRIMARY KEY GENERATED ALWAYS AS IDENTITY
  sign_id     smallint   NOT NULL CHECK (sign_id BETWEEN 1 AND 12)
  degree      smallint   NOT NULL CHECK (degree BETWEEN 0 AND 29)
  forecast_id integer    NOT NULL REFERENCES tbl_progressed_sun_forecasts_texts(forecast_id)
  UNIQUE (sign_id, degree)

public.tbl_progressed_sun_forecasts_texts
  forecast_id   integer     NOT NULL PRIMARY KEY CHECK (forecast_id BETWEEN 1 AND 27)
  forecast_text text        NOT NULL   -- edited on /admin/progressed-sun-forecasts (UPDATE only); Hebrew
                                       -- placeholders ("טקסט זמני — …") until the real texts are written
  updated_at    timestamptz NULL       -- last save from /admin/progressed-sun-forecasts; NULL = still the placeholder

public.tbl_tertiary1_forecasts
  id          bigint     NOT NULL PRIMARY KEY
  sign_id     smallint   NOT NULL CHECK (sign_id BETWEEN 1 AND 12)
  degree      smallint   NOT NULL CHECK (degree BETWEEN 0 AND 29)
  forecast_id integer    NOT NULL

public.tbl_tertiary1_forecasts_texts
  forecast_id   integer     NOT NULL PRIMARY KEY
  forecast_text text        NOT NULL   -- edited on /admin/tertiary1-forecasts (UPDATE only; one text serves many
                                       -- sign + degree rows of tbl_tertiary1_forecasts)
  updated_at    timestamptz NULL       -- last save from /admin/tertiary1-forecasts; NULL = not saved there since the
                                       -- column was added (docs/sql/2026-12-24_tertiary1_texts_updated_at.sql)

public.tbl_tertiary2_forecasts
  id          bigint     NOT NULL PRIMARY KEY
  sign_id     smallint   NOT NULL CHECK (sign_id BETWEEN 1 AND 12)
  tertiary    smallint   NOT NULL CHECK (tertiary BETWEEN 1 AND 3)
  degree      smallint   NOT NULL CHECK (degree BETWEEN 0 AND 29)
  forecast_id integer    NOT NULL

public.tbl_tertiary2_forecasts_texts
  forecast_id   integer     NOT NULL PRIMARY KEY
  forecast_text text        NOT NULL   -- edited on /admin/tertiary2-forecasts (UPDATE only)
  updated_at    timestamptz NULL       -- last save from /admin/tertiary2-forecasts
                                       -- (docs/sql/2026-12-24_tertiary2_secondary_texts_updated_at.sql)

public.tbl_moon_of_transit_daily_forecasts
  id             bigint  NOT NULL PRIMARY KEY
  moon_location  integer NOT NULL CHECK (moon_location BETWEEN 1 AND 12)
  forecast_group integer NOT NULL CHECK (forecast_group BETWEEN 1 AND 10)
  forecast_id    integer NOT NULL UNIQUE

public.tbl_moon_of_transit_daily_forecasts_texts
  forecast_id   integer     NOT NULL PRIMARY KEY
  forecast_text text        NULL
  updated_at    timestamptz NULL   -- last save from /admin/moon-forecasts; NULL = saved before 2026-12-22
                                   -- (docs/sql/2026-12-22_moon_texts_updated_at.sql)

public.tbl_landing_emails
  -- E-mail addresses entered on the landing page (/lp/moon). One row per address, lower case.
  id         bigint      NOT NULL PRIMARY KEY GENERATED ALWAYS AS IDENTITY
  email      text        NOT NULL UNIQUE CHECK (char_length(email) <= 254 AND email = lower(email))
  created_at timestamptz NOT NULL DEFAULT now()
  marketing_consent boolean NOT NULL DEFAULT false  -- True once the visitor ticks the consent checkbox; send marketing only to
                                                    -- these, and only when confirmed_at is set. Not changed by a sign-up
                                                    -- for an address that is already active and confirmed
  sun_sign   text        NULL CHECK (sun_sign IN ('Aries', ..., 'Pisces'))  -- English name, from the date of birth at sign-up
                                                  -- (the date itself is not stored); kept while active and confirmed (a
                                                  -- repeat sign-up only fills it if NULL), replaced on sign-up while
                                                  -- unconfirmed or after unsubscribing;
                                                  -- NULL for rows saved before it existed.
                                                  -- Added by docs/sql/2026-11-18_landing_emails_sun_sign.sql
  updates_active  boolean     NOT NULL DEFAULT true  -- false after unsubscribing from forecast updates; a new sign-up sets it back
                                                     -- (updates are sent only when updates_active AND confirmed_at IS NOT NULL)
  unsubscribed_at timestamptz NULL                   -- last unsubscribe from updates; cleared by a new sign-up
  last_update_key text        NULL                   -- start (UTC, 'YYYY-MM-DDTHH:MMZ') of the Moon sign period last sent
                                                     -- (or signed up / confirmed in); set by sign-up and by confirming, claimed
                                                     -- before sending. Added by docs/sql/2026-11-18_landing_updates.sql
  confirmed_at    timestamptz NULL                   -- when the address was confirmed (link in the confirmation e-mail, or the
                                                     -- admin page); NULL = not confirmed, no updates. Cleared by a sign-up after
                                                     -- unsubscribing. Rows from before double opt-in were set to created_at
  confirm_sent_at timestamptz NULL                   -- last confirmation e-mail; resends at most once per 30 minutes
                                                     -- confirmed_at and confirm_sent_at were added by
                                                     -- docs/sql/2026-11-19_landing_confirmation.sql

public.tbl_landing_email_log
  -- One row per forecast update or confirmation e-mail attempt to a landing page subscriber (send_emails.py, 5.8),
  -- and one per subscription change (unsubscribe link, sign-up again, confirm link, /admin/subscribers).
  -- Confirmation e-mail rows: update_key = the period at sign-up; recognised by their subject.
  -- (Older rows with the subject "נרשמתם לעדכוני…" are welcome e-mails, sent before double opt-in.)
  id                  bigint      NOT NULL PRIMARY KEY GENERATED ALWAYS AS IDENTITY
  landing_email_id    bigint      NULL REFERENCES tbl_landing_emails(id) ON DELETE SET NULL
  email               text        NOT NULL                        -- copied, so the log survives a deleted subscriber
  update_key          text        NULL                            -- Moon sign period start (UTC); NULL for subscription changes
  sent_at             timestamptz NOT NULL DEFAULT now()          -- indexed (DESC); the time of the event
  status              text        NOT NULL CHECK (status IN ('sent', 'failed', 'dry_run',
                                                             'unsubscribed', 'resubscribed', 'confirmed', 'admin_edit'))
  note                text        NULL                            -- subscription changes: link | one-click | sign-up | admin
                                                                  -- (+ what the admin changed); NULL for e-mails
                                                                  -- update_key NULL, the 4 new statuses and note were added by
                                                                  -- docs/sql/2026-11-19_landing_log_events.sql and
                                                                  -- docs/sql/2026-11-19_landing_confirmation.sql
  moon_sign           text        NULL                            -- English sign name
  sun_sign            text        NULL
  house               smallint    NULL                            -- 1-12, counted from the Sun sign
  forecast_group      smallint    NULL                            -- 1-2
  subject             text        NULL
  provider_message_id text        NULL                            -- Brevo message id
  error               text        NULL

public.tbl_general_videos
  -- General videos recorded or uploaded on /admin/general-videos; the code finds them by tag (general_video(tag) in
  -- app.py), e.g. 'lp-moon-intro' = the intro video of /lp/moon. One row per tag + shape. The files are in the
  -- Cloudflare R2 bucket as general/video-<id>-<shape>.mp4 + .jpg (poster).
  -- Created by docs/sql/2026-12-29_general_videos.sql
  id               bigint      NOT NULL PRIMARY KEY GENERATED ALWAYS AS IDENTITY
  tag              text        NOT NULL CHECK (char_length(tag) <= 60 AND tag ~ '^[a-z0-9]+(-[a-z0-9]+)*$')
  shape            text        NOT NULL CHECK (shape IN ('square', 'portrait', 'landscape'))
                                         -- square 1:1 720x720 · portrait 9:16 720x1280 · landscape 16:9 1280x720;
                                         -- cannot be changed once the row has a video
  caption          text        NULL CHECK (char_length(caption) <= 2000)   -- shown under the video on the page
  video_updated_at timestamptz NULL      -- when the video was last stored in R2; NULL = no video yet
                                         -- (also the ?v= of the video URL, so a replaced video is not served stale)
  created_at       timestamptz NOT NULL DEFAULT now()
  updated_at       timestamptz NOT NULL DEFAULT now()   -- last save of tag / shape / caption
  UNIQUE (tag, shape)

public.tbl_test_recipients
  -- Test recipients of the scheduled Moon of Transit e-mails (send_emails.py, Render Cron Job every 5 minutes).
  -- Managed on /admin/recipients. A recipient is due when a run time on a run day (in its timezone) has passed
  -- within the last hour and last_run is earlier than that moment.
  id                bigint      NOT NULL PRIMARY KEY GENERATED ALWAYS AS IDENTITY
  email             text        NOT NULL UNIQUE CHECK (char_length(email) <= 254 AND email = lower(email))
  first_name        text        NULL
  last_name         text        NULL
  dob               date        NOT NULL                          -- gives the Sun sign
  birth_time        time        NOT NULL DEFAULT '12:00'          -- local time at the birth place; not used by the e-mails yet
  birth_place       text        NULL                              -- place name chosen from the /geocode list
  birth_lat         double precision NULL CHECK (birth_lat BETWEEN -90 AND 90)
  birth_lon         double precision NULL CHECK (birth_lon BETWEEN -180 AND 180)
                                                                  -- place, lat and lon are all set or all NULL
  timezone          text        NOT NULL DEFAULT 'Asia/Jerusalem' -- IANA name; run_times are local to it
  run_times         time[]      NOT NULL CHECK (cardinality(run_times) > 0)   -- e.g. {08:00,20:00}
  run_days          smallint[]  NOT NULL CHECK (cardinality(run_days) > 0 AND run_days <@ {1..7})  -- ISO 1=Mon ... 7=Sun
  last_run          timestamptz NULL                              -- set when a scheduled slot is claimed, before sending
  forecast_type     text        NOT NULL DEFAULT 'moon_transit' CHECK (forecast_type IN ('moon_transit'))  -- ignored for now
  language          text        NOT NULL DEFAULT 'he'             -- he | en: wording around the (Hebrew) forecast text
  marketing_consent boolean     NOT NULL DEFAULT false            -- stored; does not affect sending yet
  active            boolean     NOT NULL DEFAULT true             -- only active recipients are sent to
  created_at        timestamptz NOT NULL DEFAULT now()

public.tbl_test_email_log
  -- One row per send attempt to a test recipient (scheduled, or the admin page's Send button).
  id                  bigint      NOT NULL PRIMARY KEY GENERATED ALWAYS AS IDENTITY
  recipient_id        bigint      NULL REFERENCES tbl_test_recipients(id) ON DELETE SET NULL
  email               text        NOT NULL                        -- copied, so the log survives a deleted recipient
  trigger             text        NOT NULL CHECK (trigger IN ('schedule', 'manual'))
  scheduled_for       timestamptz NULL                            -- the slot that was due; NULL for manual
  sent_at             timestamptz NOT NULL DEFAULT now()          -- indexed (DESC)
  status              text        NOT NULL CHECK (status IN ('sent', 'failed', 'dry_run'))
  forecast_type       text        NOT NULL
  moon_sign           text        NULL                            -- English sign name
  house               smallint    NULL                            -- 1-12, counted from the Sun sign
  forecast_group      smallint    NULL                            -- 1-2
  subject             text        NULL
  provider_message_id text        NULL                            -- Brevo message id
  error               text        NULL
