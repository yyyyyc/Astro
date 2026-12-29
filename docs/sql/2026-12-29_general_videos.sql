-- General videos (/admin/general-videos): videos recorded or uploaded by the admin that the code loads by tag,
-- e.g. the intro video of /lp/moon (tag 'lp-moon-intro').
-- Run once in the Supabase SQL editor BEFORE deploying the code that uses this table.
-- Safe to run again: the table is created only if missing.
--
-- One row per tag + shape (a page can have a square, a 9:16 and a 16:9 version of the same video and pick one for
-- the screen). The files are in the Cloudflare R2 bucket as general/video-<id>-<shape>.mp4 + .jpg (poster), named
-- by id so a tag can be renamed without touching the files.

CREATE TABLE IF NOT EXISTS public.tbl_general_videos (
  id               bigint      NOT NULL GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  tag              text        NOT NULL CHECK (char_length(tag) <= 60 AND tag ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
  shape            text        NOT NULL CHECK (shape IN ('square', 'portrait', 'landscape')),
  caption          text        NULL CHECK (char_length(caption) <= 2000),
  video_updated_at timestamptz NULL,
  created_at       timestamptz NOT NULL DEFAULT now(),
  updated_at       timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tag, shape)
);
COMMENT ON TABLE public.tbl_general_videos IS
  'General videos managed on /admin/general-videos; the code finds them by tag (one per tag + shape).';
COMMENT ON COLUMN public.tbl_general_videos.tag IS
  'Name the code uses to find the video, e.g. lp-moon-intro (lower-case letters, digits, hyphens).';
COMMENT ON COLUMN public.tbl_general_videos.shape IS
  'square = 1:1 (720x720), portrait = 9:16 (720x1280), landscape = 16:9 (1280x720).';
COMMENT ON COLUMN public.tbl_general_videos.caption IS 'Text shown under the video on the page.';
COMMENT ON COLUMN public.tbl_general_videos.video_updated_at IS
  'When the video was last stored in R2 (general/video-<id>-<shape>.mp4); NULL = no video yet.';

-- Same security as the other tables: RLS on, no access through Supabase's public API roles
ALTER TABLE public.tbl_general_videos ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.tbl_general_videos FROM anon, authenticated;

-- Check (an empty result is fine: the table exists)
SELECT id, tag, shape, caption, video_updated_at FROM public.tbl_general_videos ORDER BY tag, shape;
