-- Spuren von VAMIREO.erp und VAMIREO.project in einer Quellinstanz mit Demodaten.
-- Die Übernahme darf sie nicht übernehmen (HL-303): ERP-Rolle, ERP-Recht, Protokolleinträge.
-- Nur synthetische Daten; läuft in VAMIREO 0.37.5 und in der simulierten Quelle gleich.
INSERT INTO user_roles (user_id, role, granted_at)
SELECT id, 'erp_admin', now() FROM users WHERE username = 'carla.leitung'
ON CONFLICT DO NOTHING;
INSERT INTO role_permissions (role, permission, granted_at)
VALUES ('erp_admin', 'erp.items.read', now())
ON CONFLICT DO NOTHING;
INSERT INTO audit_events (id, occurred_at, action, entity)
VALUES (gen_random_uuid(), now(), 'erp.stock.posted', 'erp_stock'),
       (gen_random_uuid(), now(), 'project.task.created', 'project_task');
