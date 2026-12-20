CREATE INDEX items_area_id_created_at_idx ON public.items (area_id, created_at DESC);
CREATE INDEX items_author_id_idx ON public.items (author_id);
CREATE INDEX items_partner_product_id_idx ON public.items (partner_product_id);
CREATE INDEX saves_item_id_idx ON public.saves (item_id);
CREATE INDEX partner_products_category_idx ON public.partner_products (category);
CREATE INDEX partner_products_partner_id_idx ON public.partner_products (partner_id);
CREATE INDEX feed_sync_errors_run_id_idx ON public.feed_sync_errors (run_id);