-- Progressed Sun forecasts (the /progressed-sun page and /admin/progressed-sun-forecasts).
-- Run once in the Supabase SQL editor BEFORE deploying the code that uses these tables.
-- Safe to run again: tables are created only if missing, and rows are inserted only if missing
-- (texts already edited on the admin page are kept).
--
-- 27 texts in 3 groups of 9; forecast_id = (group - 1) * 9 + text number (group 1 = 1..9, 2 = 10..18, 3 = 19..27).
--   Group 1, cardinal signs (Aries, Cancer, Libra, Capricorn)
--   Group 2, fixed signs    (Taurus, Leo, Scorpio, Aquarius)
--   Group 3, mutable signs  (Gemini, Virgo, Sagittarius, Pisces)
-- In every group: degrees 1,10,19,28 = text 1 · 2,11,20,29 = text 2 · 3,12,21 = text 3 · 4,13,22 = text 4 ·
-- 5,14,23 = text 5 · 6,15,24 = text 6 · 7,16,25 = text 7 · 8,17,26 = text 8 · 9,18,27 = text 9.
-- Degree 0 differs by group: group 1 = text 9, group 2 = text 3, group 3 = text 6.

-- 1. Texts (placeholders until the real texts are written on /admin/progressed-sun-forecasts)
CREATE TABLE IF NOT EXISTS public.tbl_progressed_sun_forecasts_texts (
  forecast_id   integer     NOT NULL PRIMARY KEY CHECK (forecast_id BETWEEN 1 AND 27),
  forecast_text text        NOT NULL,
  updated_at    timestamptz NULL
);
COMMENT ON TABLE public.tbl_progressed_sun_forecasts_texts IS
  'The 27 Progressed Sun forecast texts (3 groups x 9), edited on /admin/progressed-sun-forecasts (UPDATE only).';
COMMENT ON COLUMN public.tbl_progressed_sun_forecasts_texts.updated_at IS
  'When the text was last saved from /admin/progressed-sun-forecasts. NULL = not saved there yet (placeholder).';

INSERT INTO public.tbl_progressed_sun_forecasts_texts (forecast_id, forecast_text)
SELECT (g - 1) * 9 + n,
       format('טקסט זמני — שמש מתקדמת, קבוצה %s, טקסט %s. הטקסט המלא ייכתב בקרוב.', g, n)
FROM generate_series(1, 3) AS g, generate_series(1, 9) AS n
ON CONFLICT (forecast_id) DO NOTHING;

-- 2. Which text each sign + degree of the progressed Sun uses (360 rows)
CREATE TABLE IF NOT EXISTS public.tbl_progressed_sun_forecasts (
  id          bigint   NOT NULL GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  sign_id     smallint NOT NULL CHECK (sign_id BETWEEN 1 AND 12),
  degree      smallint NOT NULL CHECK (degree BETWEEN 0 AND 29),
  forecast_id integer  NOT NULL REFERENCES public.tbl_progressed_sun_forecasts_texts(forecast_id),
  UNIQUE (sign_id, degree)
);
COMMENT ON TABLE public.tbl_progressed_sun_forecasts IS
  'Progressed Sun sign (tbl_signs.sign_id) + whole degree -> forecast text (tbl_progressed_sun_forecasts_texts).';

INSERT INTO public.tbl_progressed_sun_forecasts (sign_id, degree, forecast_id)
SELECT s, d,
       (grp - 1) * 9 + CASE WHEN d = 0 THEN (ARRAY[9, 3, 6])[grp] ELSE (d - 1) % 9 + 1 END
FROM generate_series(1, 12) AS s
CROSS JOIN generate_series(0, 29) AS d
CROSS JOIN LATERAL (SELECT (s - 1) % 3 + 1 AS grp) AS m   -- 1 cardinal, 2 fixed, 3 mutable
ON CONFLICT (sign_id, degree) DO NOTHING;

-- 3. Same security as the other tables: RLS on, no access through Supabase's public API roles
ALTER TABLE public.tbl_progressed_sun_forecasts_texts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tbl_progressed_sun_forecasts       ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.tbl_progressed_sun_forecasts_texts FROM anon, authenticated;
REVOKE ALL ON public.tbl_progressed_sun_forecasts       FROM anon, authenticated;

-- 4. Check (should return 27 rows: each text with its signs and degrees, 360 uses in all)
SELECT f.forecast_id,
       string_agg(DISTINCT s.sign_name, ', ') AS signs,
       string_agg(DISTINCT f.degree::text, ',' ORDER BY f.degree::text) AS degrees,
       count(*) AS uses
FROM public.tbl_progressed_sun_forecasts f
JOIN public.tbl_signs s ON s.sign_id = f.sign_id
GROUP BY f.forecast_id
ORDER BY f.forecast_id;
