-- When each Tertiary I forecast text was last saved, shown on /admin/tertiary1-forecasts.
-- Run once in the Supabase SQL editor. The code works before it is run (the page then shows no text dates).
-- Texts saved before this column existed keep NULL ("not recorded") until they are saved again.

ALTER TABLE public.tbl_tertiary1_forecasts_texts
  ADD COLUMN IF NOT EXISTS updated_at timestamptz NULL;
COMMENT ON COLUMN public.tbl_tertiary1_forecasts_texts.updated_at IS
  'When the text was last saved from /admin/tertiary1-forecasts. NULL = saved before this column existed.';
