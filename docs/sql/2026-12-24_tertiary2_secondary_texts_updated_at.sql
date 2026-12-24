-- When each Tertiary II and Secondary Progression forecast text was last saved, shown on
-- /admin/tertiary2-forecasts and /admin/secondary-forecasts.
-- Run once in the Supabase SQL editor. The code works before it is run (the pages then show no text dates).
-- Texts not saved since this column was added keep NULL ("not recorded").

ALTER TABLE public.tbl_tertiary2_forecasts_texts
  ADD COLUMN IF NOT EXISTS updated_at timestamptz NULL;
COMMENT ON COLUMN public.tbl_tertiary2_forecasts_texts.updated_at IS
  'When the text was last saved from /admin/tertiary2-forecasts. NULL = not saved there since this column existed.';

ALTER TABLE public.tbl_secondary_progression_forecasts_texts
  ADD COLUMN IF NOT EXISTS updated_at timestamptz NULL;
COMMENT ON COLUMN public.tbl_secondary_progression_forecasts_texts.updated_at IS
  'When the text was last saved from /admin/secondary-forecasts. NULL = not saved there since this column existed.';
