BEGIN;
CREATE EXTENSION IF NOT EXISTS pgtap;

SELECT plan(5);

-- Fixture users (from seed.sql)
-- User A: b1111111-... area A; User B: b2222222-... area B

SELECT set_config('request.jwt.claims', '{"sub":"b1111111-1111-1111-1111-111111111111","role":"authenticated"}', true);
SET LOCAL ROLE authenticated;

SELECT results_eq(
  $$ SELECT count(*)::int FROM public.items $$,
  ARRAY[1],
  'User in area A sees only their area items'
);

RESET ROLE;
SELECT set_config('request.jwt.claims', '{"sub":"b1111111-1111-1111-1111-111111111111","role":"authenticated"}', true);
SET LOCAL ROLE authenticated;

SELECT throws_ok(
  $$ INSERT INTO public.items (author_id, partner_product_id, area_id, feedback, rating)
     VALUES (
       'b1111111-1111-1111-1111-111111111111',
       'c2222222-2222-2222-2222-222222222222',
       'a2222222-2222-2222-2222-222222222222',
       'cross-area attempt',
       3
     ) $$,
  'new row violates row-level security policy for table "items"',
  'Cannot insert item into another area'
);

SELECT is(
  (SELECT count(*)::int FROM public.feed_sync_runs),
  0,
  'serendy_app path cannot read feed_sync_runs (no policy)'
);

RESET ROLE;
SELECT set_config('request.jwt.claims', '{"sub":"b2222222-2222-2222-2222-222222222222","role":"authenticated"}', true);
SET LOCAL ROLE authenticated;

SELECT is(
  (SELECT author_display FROM public.area_feed WHERE item_id = 'd2222222-2222-2222-2222-222222222222'),
  'Someone nearby',
  'Anonymous posts mask author in area_feed'
);

SELECT is(
  (SELECT author_id FROM public.area_feed WHERE item_id = 'd2222222-2222-2222-2222-222222222222'),
  NULL::uuid,
  'Anonymous posts do not expose author_id'
);

SELECT * FROM finish();
ROLLBACK;