CREATE OR REPLACE VIEW public.area_feed
WITH (security_invoker = true) AS
SELECT
  i.id AS item_id,
  i.area_id,
  i.partner_product_id,
  pp.name AS product_name,
  pp.category,
  pp.brand,
  pp.price_paise,
  pp.image_url,
  i.photo_path,
  i.feedback,
  i.rating,
  i.is_anonymous,
  CASE WHEN i.is_anonymous THEN NULL ELSE i.author_id END AS author_id,
  CASE
    WHEN i.is_anonymous THEN 'Someone nearby'
    ELSE p.display_name
  END AS author_display,
  i.created_at
FROM public.items i
INNER JOIN public.partner_products pp ON pp.id = i.partner_product_id
LEFT JOIN public.profiles p ON p.id = i.author_id AND NOT i.is_anonymous;

GRANT SELECT ON public.area_feed TO serendy_app;