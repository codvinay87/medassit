-- Dedicated DB roles (must run before RLS policies). Passwords are NOT set here (local/cloud via MANUAL-STEPS).

DO $$
BEGIN
  CREATE ROLE serendy_app NOLOGIN NOINHERIT NOBYPASSRLS;
EXCEPTION
  WHEN duplicate_object THEN NULL;
END
$$;

DO $$
BEGIN
  CREATE ROLE serendy_importer NOLOGIN;
EXCEPTION
  WHEN duplicate_object THEN NULL;
END
$$;

GRANT USAGE ON SCHEMA public TO serendy_app, serendy_importer;

GRANT SELECT ON ALL TABLES IN SCHEMA public TO serendy_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO serendy_app;

GRANT SELECT, INSERT, UPDATE ON public.partner_products TO serendy_importer;
GRANT SELECT, INSERT, UPDATE ON public.feed_sync_runs TO serendy_importer;
GRANT SELECT, INSERT, UPDATE ON public.feed_sync_errors TO serendy_importer;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.saves TO serendy_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.items TO serendy_app;

GRANT authenticated TO serendy_app;