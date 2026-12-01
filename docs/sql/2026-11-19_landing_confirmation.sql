-- Double opt-in for landing page subscribers: updates are sent only after the address is confirmed
-- through the link in the confirmation e-mail. Existing subscribers are marked as confirmed.
-- Also includes 2026-11-19_landing_log_events.sql (every statement is safe to run again).
-- Run once, before deploying the code that uses it.

BEGIN;

-- 1. Confirmation state of each subscriber
ALTER TABLE public.tbl_landing_emails ADD COLUMN IF NOT EXISTS confirmed_at timestamptz NULL;
ALTER TABLE public.tbl_landing_emails ADD COLUMN IF NOT EXISTS confirm_sent_at timestamptz NULL;
COMMENT ON COLUMN public.tbl_landing_emails.confirmed_at IS
  'When the address was confirmed (link in the confirmation e-mail, or the admin page). NULL = not confirmed: '
  'no updates are sent. Cleared by a sign-up after unsubscribing.';
COMMENT ON COLUMN public.tbl_landing_emails.confirm_sent_at IS
  'Last confirmation e-mail; limits resends to one per 30 minutes.';

-- 2. Subscribers who signed up before double opt-in count as confirmed
UPDATE public.tbl_landing_emails SET confirmed_at = created_at WHERE confirmed_at IS NULL;

-- 3. Log: subscription changes (from 2026-11-19_landing_log_events.sql) and the new 'confirmed' status
ALTER TABLE public.tbl_landing_email_log DROP CONSTRAINT IF EXISTS tbl_landing_email_log_status_check;
ALTER TABLE public.tbl_landing_email_log ADD CONSTRAINT tbl_landing_email_log_status_check
  CHECK (status IN ('sent', 'failed', 'dry_run', 'unsubscribed', 'resubscribed', 'confirmed', 'admin_edit'));
ALTER TABLE public.tbl_landing_email_log ALTER COLUMN update_key DROP NOT NULL;
ALTER TABLE public.tbl_landing_email_log ADD COLUMN IF NOT EXISTS note text NULL;
COMMENT ON COLUMN public.tbl_landing_email_log.note IS
  'For subscription changes: link | one-click | sign-up | admin, plus what the admin changed. NULL for e-mails.';

COMMIT;
