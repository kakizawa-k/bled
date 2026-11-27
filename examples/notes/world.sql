-- Sample world for the notes example. Shape only: nothing here is run by `python -m bled`.
-- Two tenants, two users per tenant with different roles, and a few notes.
create schema if not exists app;
create table app.tenants (id text primary key, name text not null);
create table app.users (id text primary key, tenant_id text not null references app.tenants(id), name text not null, role text not null check (role in ('admin', 'member')));
create table app.notes (id bigint generated always as identity primary key, tenant_id text not null references app.tenants(id), title text not null, pinned boolean not null default false, author_id text not null references app.users(id));
create table app.idempotency_keys (tenant_id text not null, key text not null, primary key (tenant_id, key));
create table app.outbox (id bigint generated always as identity primary key, tenant_id text not null, dest text not null, payload jsonb not null);
create table app.jobs (id bigint generated always as identity primary key, tenant_id text not null, job text not null, arg text);
create table app.audit_log (id bigint generated always as identity primary key, tenant_id text not null, user_id text, category text not null, action text not null, status text not null, target_type text, target_id text, metadata jsonb, created_at timestamptz not null);

insert into app.tenants (id, name) values ('t1', 'Tenant One'), ('t2', 'Tenant Two');
insert into app.users (id, tenant_id, name, role) values
  ('u1', 't1', 'Alice', 'admin'), ('u2', 't1', 'Bob', 'member'),
  ('u3', 't2', 'Carol', 'admin'), ('u4', 't2', 'Dave', 'member');
insert into app.notes (tenant_id, title, author_id) values
  ('t1', 'welcome', 'u1'), ('t1', 'todo', 'u2'), ('t2', 'welcome', 'u3');
