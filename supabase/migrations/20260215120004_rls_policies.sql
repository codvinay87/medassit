-- RLS per build doc 4.7 (auth.uid() from request.jwt.claims sub).

CREATE OR REPLACE FUNCTION public.my_area_id()
RETURNS uuid
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT area_id FROM public.profiles WHERE id = auth.uid();
$$;

ALTER TABLE public.areas ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.partner_products ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.saves ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.feed_sync_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.feed_sync_errors ENABLE ROW LEVEL SECURITY;

CREATE POLICY areas_read_all ON public.areas
  FOR SELECT TO authenticated USING (true);

CREATE POLICY profiles_select_own ON public.profiles
  FOR SELECT TO authenticated USING (id = auth.uid());

CREATE POLICY profiles_update_own ON public.profiles
  FOR UPDATE TO authenticated
  USING (id = auth.uid())
  WITH CHECK (id = auth.uid());

CREATE POLICY products_read_all ON public.partner_products
  FOR SELECT TO authenticated USING (true);

CREATE POLICY products_importer_select ON public.partner_products
  FOR SELECT TO serendy_importer USING (true);

CREATE POLICY products_importer_insert ON public.partner_products
  FOR INSERT TO serendy_importer WITH CHECK (true);

CREATE POLICY products_importer_update ON public.partner_products
  FOR UPDATE TO serendy_importer USING (true) WITH CHECK (true);

CREATE POLICY items_select_same_area ON public.items
  FOR SELECT TO authenticated USING (area_id = public.my_area_id());

CREATE POLICY items_insert_own ON public.items
  FOR INSERT TO authenticated
  WITH CHECK (author_id = auth.uid() AND area_id = public.my_area_id());

CREATE POLICY items_update_own ON public.items
  FOR UPDATE TO authenticated USING (author_id = auth.uid());

CREATE POLICY items_delete_own ON public.items
  FOR DELETE TO authenticated USING (author_id = auth.uid());

CREATE POLICY saves_all_own ON public.saves
  FOR ALL TO authenticated USING (user_id = auth.uid()) WITH CHECK (user_id = auth.uid());

-- feed_sync_*: RLS on, no policies for serendy_app (importer writes via serendy_importer policies below).

CREATE POLICY feed_sync_runs_importer_all ON public.feed_sync_runs
  FOR ALL TO serendy_importer USING (true) WITH CHECK (true);

CREATE POLICY feed_sync_errors_importer_all ON public.feed_sync_errors
  FOR ALL TO serendy_importer USING (true) WITH CHECK (true);

GRANT EXECUTE ON FUNCTION public.my_area_id() TO authenticated;