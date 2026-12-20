CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS citext;
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE roles (
  id smallint PRIMARY KEY,
  code text NOT NULL UNIQUE,
  name text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE users (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  full_name text NOT NULL,
  email citext UNIQUE,
  phone_e164 text UNIQUE CHECK (phone_e164 ~ '^\+[1-9]\d{7,14}$'),
  password_hash text NOT NULL,
  telegram_chat_id text UNIQUE,
  preferred_channel text NOT NULL DEFAULT 'whatsapp' CHECK (preferred_channel IN ('whatsapp','telegram','email')),
  external_user_id text UNIQUE,
  is_active boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE user_roles (
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  role_id smallint NOT NULL REFERENCES roles(id),
  granted_by uuid REFERENCES users(id),
  granted_at timestamptz NOT NULL DEFAULT now(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, role_id)
);
CREATE INDEX user_roles_role_id_idx ON user_roles(role_id);

CREATE TABLE areas (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  code text NOT NULL UNIQUE,
  name text NOT NULL,
  city text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE addresses (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  area_id uuid NOT NULL REFERENCES areas(id),
  label text,
  line1 text NOT NULL,
  pincode text NOT NULL,
  lat numeric(9,6) NOT NULL,
  lon numeric(9,6) NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX addresses_user_id_idx ON addresses(user_id);

CREATE TABLE stores (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  code text NOT NULL UNIQUE,
  name text NOT NULL,
  area_id uuid NOT NULL REFERENCES areas(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX stores_area_id_idx ON stores(area_id);

CREATE TABLE store_staff (
  store_id uuid NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (store_id, user_id)
);

CREATE TABLE driver_locations (
  user_id uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  home_lat numeric(9,6) NOT NULL,
  home_lon numeric(9,6) NOT NULL,
  last_lat numeric(9,6) NOT NULL,
  last_lon numeric(9,6) NOT NULL,
  last_updated_at timestamptz NOT NULL DEFAULT now(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE medicines (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  sku text NOT NULL UNIQUE,
  name text NOT NULL,
  generic_name text,
  form text,
  strength text,
  is_life_saving boolean NOT NULL DEFAULT false,
  storage_notes text,
  price_paise integer NOT NULL DEFAULT 0 CHECK (price_paise >= 0),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX medicines_life_saving_idx ON medicines(is_life_saving) WHERE is_life_saving = true;

CREATE TABLE orders (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  external_order_id text NOT NULL UNIQUE,
  customer_id uuid NOT NULL REFERENCES users(id),
  store_id uuid NOT NULL REFERENCES stores(id),
  address_id uuid NOT NULL REFERENCES addresses(id),
  status text NOT NULL CHECK (status IN ('placed','packed','out_for_delivery','delivered','cancelled')),
  has_life_saving boolean NOT NULL DEFAULT false,
  alert_status text NOT NULL DEFAULT 'NONE' CHECK (alert_status IN ('NONE','NEW','CALL_NOW','IN_CALL','DONE')),
  placed_at timestamptz,
  delivered_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX orders_customer_id_idx ON orders(customer_id);
CREATE INDEX orders_store_placed_idx ON orders(store_id, placed_at DESC);
CREATE INDEX orders_life_saving_placed_idx ON orders(placed_at DESC) WHERE has_life_saving;

CREATE TABLE order_items (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  order_id uuid NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
  medicine_id uuid NOT NULL REFERENCES medicines(id),
  qty integer NOT NULL CHECK (qty > 0),
  price_paise integer NOT NULL CHECK (price_paise >= 0),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE deliveries (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  order_id uuid NOT NULL UNIQUE REFERENCES orders(id) ON DELETE CASCADE,
  rider_id uuid NOT NULL REFERENCES users(id),
  status text NOT NULL CHECK (status IN ('assigned','picked_up','delivered','failed')),
  picked_up_at timestamptz,
  delivered_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX deliveries_rider_status_idx ON deliveries(rider_id, status);

CREATE TABLE wallets (
  user_id uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  balance_paise bigint NOT NULL CHECK (balance_paise >= 0),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE wallet_transactions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  order_id uuid REFERENCES orders(id) ON DELETE SET NULL,
  type text NOT NULL CHECK (type IN ('seed_credit','order_debit','refund')),
  amount_paise bigint NOT NULL CHECK (amount_paise > 0),
  balance_after_paise bigint NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (order_id, type)
);

CREATE SEQUENCE ticket_no_seq START 1;

CREATE TABLE calls (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  order_id uuid NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
  agent_id uuid REFERENCES users(id),
  status text NOT NULL CHECK (status IN ('PENDING','IN_PROGRESS','COMPLETED')),
  outcome text CHECK (outcome IN ('reached_ok','reached_concern','not_reachable')),
  notes text,
  started_at timestamptz,
  ended_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE tickets (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  ticket_no text NOT NULL UNIQUE,
  order_id uuid NOT NULL REFERENCES orders(id),
  call_id uuid REFERENCES calls(id),
  type text NOT NULL CHECK (type IN ('CHECKIN','CALLBACK','AMBULANCE')),
  status text NOT NULL CHECK (status IN (
    'OPEN','CHECKIN_SENT','NEEDS_CALLBACK','ESCALATED','AMBULANCE_ASSIGNED',
    'AMBULANCE_COMPLETED','RESOLVED','CLOSED','CANCELLED'
  )),
  priority text NOT NULL DEFAULT 'NORMAL' CHECK (priority IN ('LOW','NORMAL','HIGH','CRITICAL')),
  assigned_agent_id uuid REFERENCES users(id),
  source text NOT NULL DEFAULT 'dashboard' CHECK (source IN ('dashboard','n8n','mcp','scheduler')),
  idempotency_key text UNIQUE,
  opened_at timestamptz NOT NULL DEFAULT now(),
  closed_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX tickets_status_priority_idx ON tickets(status, priority, opened_at);
CREATE INDEX tickets_assigned_idx ON tickets(assigned_agent_id, status);
CREATE UNIQUE INDEX uq_tickets_open_per_order_type ON tickets(order_id, type)
  WHERE status NOT IN ('CLOSED','CANCELLED');

CREATE TABLE ticket_events (
  id bigserial PRIMARY KEY,
  ticket_id uuid NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
  from_status text,
  to_status text NOT NULL,
  actor_type text NOT NULL,
  actor_id uuid,
  reason text,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ticket_events_ticket_idx ON ticket_events(ticket_id, created_at);

CREATE TABLE checkins (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  ticket_id uuid NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
  session_code text NOT NULL UNIQUE,
  status text NOT NULL CHECK (status IN ('SCHEDULED','SENT','REPLIED','TIMED_OUT','CANCELLED','FAILED')),
  scheduled_for timestamptz NOT NULL,
  n8n_started_at timestamptz,
  sent_at timestamptz,
  replied_at timestamptz,
  reply_choice text CHECK (reply_choice IN ('ALL_GOOD','TALK','AMBULANCE','OTHER')),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX checkins_status_scheduled_idx ON checkins(status, scheduled_for);

CREATE TABLE messages (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  ticket_id uuid REFERENCES tickets(id) ON DELETE SET NULL,
  checkin_id uuid REFERENCES checkins(id) ON DELETE SET NULL,
  channel text NOT NULL CHECK (channel IN ('whatsapp','telegram','email','web')),
  direction text NOT NULL CHECK (direction IN ('outbound','inbound')),
  body_preview text,
  provider_message_id text UNIQUE,
  status text NOT NULL CHECK (status IN ('queued','sent','delivered','read','failed','received')),
  error text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX messages_ticket_created_idx ON messages(ticket_id, created_at);

CREATE TABLE symptom_logs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  ticket_id uuid NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
  logged_by uuid NOT NULL REFERENCES users(id),
  text text NOT NULL,
  severity text NOT NULL CHECK (severity IN ('mild','moderate','severe')),
  matched_chunk_ids uuid[],
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE ambulance_requests (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  ticket_id uuid NOT NULL REFERENCES tickets(id),
  requested_via text NOT NULL CHECK (requested_via IN ('whatsapp','telegram','agent','mcp')),
  driver_id uuid REFERENCES users(id),
  status text NOT NULL CHECK (status IN (
    'REQUESTED','ASSIGNED','EN_ROUTE','ARRIVED','HANDED_OVER','CANCELLED'
  )),
  pickup_area_id uuid REFERENCES areas(id),
  idempotency_key text UNIQUE,
  distance_km numeric(6,2),
  requested_at timestamptz NOT NULL DEFAULT now(),
  assigned_at timestamptz,
  en_route_at timestamptz,
  arrived_at timestamptz,
  completed_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ambulance_requests_driver_status_idx ON ambulance_requests(driver_id, status);

CREATE TABLE doc_sources (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  title text NOT NULL,
  url text NOT NULL,
  licence text,
  medicine_id uuid REFERENCES medicines(id),
  content_hash text NOT NULL UNIQUE,
  ingested_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE doc_chunks (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  source_id uuid NOT NULL REFERENCES doc_sources(id) ON DELETE CASCADE,
  chunk_index integer NOT NULL,
  section text,
  content text NOT NULL,
  tags text[],
  token_count integer,
  embedding vector(768),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (source_id, chunk_index)
);
CREATE INDEX doc_chunks_source_id_idx ON doc_chunks(source_id);
CREATE INDEX doc_chunks_embedding_hnsw_idx ON doc_chunks
  USING hnsw (embedding vector_cosine_ops);

CREATE TABLE cost_rates (
  cost_type text NOT NULL,
  unit_cost_inr numeric(12,4) NOT NULL,
  effective_from date NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (cost_type, effective_from)
);

INSERT INTO cost_rates (cost_type, unit_cost_inr, effective_from) VALUES
  ('whatsapp_message', 0.5000, '2026-01-01'),
  ('telegram_message', 0.0000, '2026-01-01'),
  ('gmail', 0.0000, '2026-01-01'),
  ('embedding_tokens', 0.0001, '2026-01-01'),
  ('n8n_execution', 0.0100, '2026-01-01');

CREATE TABLE task_costs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  ticket_id uuid REFERENCES tickets(id) ON DELETE SET NULL,
  cost_type text NOT NULL,
  quantity numeric NOT NULL,
  unit_cost_inr numeric(12,4) NOT NULL,
  amount_inr numeric(12,4) NOT NULL,
  ref_id text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX task_costs_ticket_id_idx ON task_costs(ticket_id);

CREATE TABLE webhook_events (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  source text NOT NULL,
  event_id text NOT NULL UNIQUE,
  event_type text NOT NULL,
  payload jsonb NOT NULL,
  signature_ok boolean,
  status text NOT NULL CHECK (status IN ('RECEIVED','PROCESSED','FAILED','DUPLICATE')),
  error text,
  received_at timestamptz NOT NULL DEFAULT now(),
  processed_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX webhook_events_received_idx ON webhook_events(received_at DESC);

CREATE TABLE outbox (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  topic text NOT NULL,
  payload jsonb NOT NULL,
  attempts integer NOT NULL DEFAULT 0,
  next_attempt_at timestamptz NOT NULL DEFAULT now(),
  sent_at timestamptz,
  last_error text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX outbox_unsent_idx ON outbox(next_attempt_at) WHERE sent_at IS NULL;

CREATE TABLE sync_logs (
  id bigserial PRIMARY KEY,
  source text NOT NULL CHECK (source IN ('n8n','outbox','feed_import')),
  level text NOT NULL,
  workflow text,
  node text,
  message text NOT NULL,
  execution_id text,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE dashboard_events (
  id bigserial PRIMARY KEY,
  event_type text NOT NULL,
  payload jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX dashboard_events_created_idx ON dashboard_events(created_at);

CREATE TABLE idempotency_keys (
  key text PRIMARY KEY,
  response_body jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);