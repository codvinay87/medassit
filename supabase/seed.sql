-- Local feed fixtures (areas, profiles, catalog rows, items for pgTAP / API demos).

INSERT INTO public.areas (id, code, name)
VALUES
  ('a1111111-1111-1111-1111-111111111111', 'AREA-A', 'Koramangala demo'),
  ('a2222222-2222-2222-2222-222222222222', 'AREA-B', 'Indiranagar demo')
ON CONFLICT (code) DO NOTHING;

INSERT INTO public.profiles (id, display_name, area_id)
VALUES
  ('b1111111-1111-1111-1111-111111111111', 'Feed User A', 'a1111111-1111-1111-1111-111111111111'),
  ('b2222222-2222-2222-2222-222222222222', 'Feed User B', 'a2222222-2222-2222-2222-222222222222')
ON CONFLICT (id) DO NOTHING;

INSERT INTO public.partner_products (
  id, partner_id, partner_sku, name, category, brand, image_url, price_paise, content_hash
)
VALUES
  (
    'c1111111-1111-1111-1111-111111111111',
    'serendy',
    'SEED-SKU-A',
    'Demo kettle',
    'home',
    'Serendy',
  'https://example.com/kettle.jpg',
    49900,
    'seed-hash-a'
  ),
  (
    'c2222222-2222-2222-2222-222222222222',
    'serendy',
    'SEED-SKU-B',
    'Demo lamp',
    'home',
    'Serendy',
    'https://example.com/lamp.jpg',
    29900,
    'seed-hash-b'
  )
ON CONFLICT (partner_id, partner_sku) DO NOTHING;

INSERT INTO public.items (
  id, author_id, partner_product_id, area_id, feedback, rating, is_anonymous, created_at
)
VALUES
  (
    'd1111111-1111-1111-1111-111111111111',
    'b1111111-1111-1111-1111-111111111111',
    'c1111111-1111-1111-1111-111111111111',
    'a1111111-1111-1111-1111-111111111111',
    'Works great in my kitchen.',
    5,
    false,
    now() - interval '2 days'
  ),
  (
    'd2222222-2222-2222-2222-222222222222',
    'b2222222-2222-2222-2222-222222222222',
    'c2222222-2222-2222-2222-222222222222',
    'a2222222-2222-2222-2222-222222222222',
    'Nice warm light.',
    4,
    true,
    now() - interval '1 day'
  )
ON CONFLICT (id) DO NOTHING;