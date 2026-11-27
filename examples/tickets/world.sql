-- Sample world for the tickets example. Shape only: nothing here is run by `python -m bled`.
-- Two tenants; three roles (requester, agent, admin); tickets and their messages; the shared audit log.
create schema if not exists app;
create table app.tenants (id text primary key, name text not null);
create table app.users (id text primary key, tenant_id text not null references app.tenants(id), name text not null,
  role text not null check (role in ('requester', 'agent', 'admin')));
create table app.tickets (id bigint generated always as identity primary key, tenant_id text not null references app.tenants(id),
  requester_id text not null references app.users(id), title text not null check (char_length(title) between 1 and 100),
  priority int not null check (priority between 1 and 3),
  status text not null default 'open' check (status in ('open', 'in_progress', 'closed')),
  assignee_id text references app.users(id), updated_at timestamptz not null default now());
create table app.ticket_messages (id bigint generated always as identity primary key, tenant_id text not null references app.tenants(id),
  ticket_id bigint not null references app.tickets(id), author_id text not null references app.users(id), body text not null);
create table app.audit_log (id bigint generated always as identity primary key, tenant_id text not null, user_id text, category text not null,
  action text not null, status text not null, target_type text, target_id text, metadata jsonb, created_at timestamptz not null);

insert into app.tenants (id, name) values ('t1', 'Tenant One'), ('t2', 'Tenant Two');
insert into app.users (id, tenant_id, name, role) values
  ('u1', 't1', 'Alice', 'admin'), ('u2', 't1', 'Bob', 'agent'), ('u3', 't1', 'Carol', 'requester'),
  ('u4', 't2', 'Dave', 'admin'), ('u5', 't2', 'Erin', 'requester');
insert into app.tickets (tenant_id, requester_id, title, priority, status, assignee_id) values
  ('t1', 'u3', 'printer is jammed', 2, 'open', null), ('t1', 'u3', 'vpn drops', 1, 'in_progress', 'u2'),
  ('t1', 'u3', 'old request', 3, 'closed', 'u2'), ('t2', 'u5', 'cannot log in', 1, 'open', null);
insert into app.ticket_messages (tenant_id, ticket_id, author_id, body) values
  ('t1', 1, 'u3', 'the printer on floor 2 is jammed'), ('t1', 2, 'u3', 'vpn drops every hour'), ('t2', 4, 'u5', 'cannot log in');
