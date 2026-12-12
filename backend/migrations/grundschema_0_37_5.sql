-- Grundschema von VAMIREO.doku (HL-201).
--
-- Erzeugt mit pg_dump --schema-only aus einer Datenbank, auf die alle Migrationen von
-- VAMIREO 0.37.5 (Commit 25d33ec) angewendet wurden, ohne die Tabellen und Funktionen von
-- VAMIREO.erp (erp_*) und VAMIREO.project (prj_*). Nicht von Hand ändern: Schemaänderungen
-- gehören in neue Alembic-Migrationen. Der Test test_grundschema.py vergleicht dieses Schema mit
-- dem Ergebnis der Migrationen.

CREATE FUNCTION public.audit_events_append_only() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    RAISE EXCEPTION 'audit_events ist unveraenderlich (nur INSERT erlaubt)';
END;
$$;

CREATE FUNCTION public.client_history_append_only() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    RAISE EXCEPTION 'client_history ist unveraenderlich (nur INSERT erlaubt)';
END;
$$;

CREATE FUNCTION public.forbid_update_delete() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    RAISE EXCEPTION '% ist unveraenderlich (nur INSERT erlaubt)', TG_TABLE_NAME;
END;
$$;

CREATE TABLE public.app_settings (
    key character varying(50) NOT NULL,
    value text,
    updated_at timestamp with time zone NOT NULL,
    updated_by uuid
);

CREATE TABLE public.attachments (
    id uuid NOT NULL,
    documentation_id uuid NOT NULL,
    filename character varying(200) NOT NULL,
    content_type character varying(100) NOT NULL,
    size_bytes integer NOT NULL,
    sha256 character varying(64) NOT NULL,
    storage_name character varying(64) NOT NULL,
    scan_status character varying(20) NOT NULL,
    uploaded_by uuid NOT NULL,
    uploaded_at timestamp with time zone NOT NULL,
    after_final boolean NOT NULL,
    status character varying(20) NOT NULL,
    removed_at timestamp with time zone,
    removed_by uuid
);

CREATE TABLE public.audit_events (
    id uuid NOT NULL,
    occurred_at timestamp with time zone NOT NULL,
    actor_id uuid,
    action character varying(80) NOT NULL,
    entity character varying(80),
    entity_id character varying(64),
    details json
);

CREATE TABLE public.auth_sessions (
    token_hash character varying(64) NOT NULL,
    user_id uuid NOT NULL,
    csrf_token character varying(64) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    last_seen_at timestamp with time zone NOT NULL,
    expires_at timestamp with time zone NOT NULL
);

CREATE TABLE public.care_groups (
    id uuid NOT NULL,
    name character varying(200) NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    department_id uuid NOT NULL
);

CREATE TABLE public.client_assignments (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    client_id uuid NOT NULL,
    valid_from timestamp with time zone NOT NULL,
    valid_until timestamp with time zone,
    created_at timestamp with time zone NOT NULL,
    created_by uuid
);

CREATE TABLE public.client_consents (
    id uuid NOT NULL,
    client_id uuid NOT NULL,
    purpose_id uuid NOT NULL,
    decision character varying(20) NOT NULL,
    declared_on date NOT NULL,
    given_by character varying(200) NOT NULL,
    valid_until date,
    note character varying(500),
    document_id uuid,
    created_at timestamp with time zone NOT NULL,
    created_by uuid NOT NULL,
    revoked_on date,
    revoked_by uuid,
    revoke_note character varying(500),
    CONSTRAINT ck_client_consents_decision CHECK (((decision)::text = ANY ((ARRAY['granted'::character varying, 'refused'::character varying])::text[])))
);

CREATE TABLE public.client_contacts (
    id uuid NOT NULL,
    client_id uuid NOT NULL,
    person_id uuid NOT NULL,
    role_id uuid NOT NULL,
    valid_from date NOT NULL,
    valid_until date,
    is_emergency boolean NOT NULL,
    note character varying(500),
    created_at timestamp with time zone NOT NULL,
    created_by uuid,
    updated_at timestamp with time zone NOT NULL,
    updated_by uuid,
    CONSTRAINT ck_client_contacts_period CHECK (((valid_until IS NULL) OR (valid_until >= valid_from)))
);

CREATE TABLE public.client_doc_types (
    id uuid NOT NULL,
    name character varying(100) NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE public.client_documents (
    id uuid NOT NULL,
    client_id uuid NOT NULL,
    doc_type_id uuid NOT NULL,
    title character varying(200) NOT NULL,
    description character varying(1000),
    document_date date,
    valid_until date,
    review_on date,
    filename character varying(200) NOT NULL,
    content_type character varying(100) NOT NULL,
    size_bytes integer NOT NULL,
    sha256 character varying(64) NOT NULL,
    storage_name character varying(64) NOT NULL,
    scan_status character varying(20) NOT NULL,
    uploaded_by uuid NOT NULL,
    uploaded_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    status character varying(20) NOT NULL,
    archived_at timestamp with time zone,
    archived_by uuid,
    archive_reason character varying(500)
);

CREATE TABLE public.client_favorites (
    user_id uuid NOT NULL,
    client_id uuid NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE public.client_group_memberships (
    id uuid NOT NULL,
    client_id uuid NOT NULL,
    group_id uuid NOT NULL,
    valid_from timestamp with time zone NOT NULL,
    valid_until timestamp with time zone,
    created_at timestamp with time zone NOT NULL,
    created_by uuid
);

CREATE TABLE public.client_history (
    id uuid NOT NULL,
    client_id uuid NOT NULL,
    changed_at timestamp with time zone NOT NULL,
    changed_by uuid,
    source character varying(20) NOT NULL,
    import_job_id uuid,
    reason character varying(500),
    changes json NOT NULL
);

CREATE TABLE public.client_notes (
    id uuid NOT NULL,
    client_id uuid NOT NULL,
    text character varying(500) NOT NULL,
    valid_until date,
    created_at timestamp with time zone NOT NULL,
    created_by uuid NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    updated_by uuid,
    status character varying(20) NOT NULL,
    archived_at timestamp with time zone,
    archived_by uuid
);

CREATE TABLE public.client_phone_purposes (
    phone_id uuid NOT NULL,
    purpose_id uuid NOT NULL
);

CREATE TABLE public.client_phones (
    id uuid NOT NULL,
    client_id uuid NOT NULL,
    number character varying(20) NOT NULL,
    label character varying(100),
    whatsapp_ok boolean NOT NULL,
    note character varying(300),
    status character varying(20) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    created_by uuid,
    updated_at timestamp with time zone NOT NULL,
    CONSTRAINT ck_client_phones_status CHECK (((status)::text = ANY ((ARRAY['active'::character varying, 'archived'::character varying])::text[])))
);

CREATE TABLE public.clients (
    id uuid NOT NULL,
    customer_number character varying(50) NOT NULL,
    first_name character varying(100) NOT NULL,
    last_name character varying(100) NOT NULL,
    birth_date date,
    birth_place character varying(100),
    entry_date date,
    department character varying(100),
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    archived_at timestamp with time zone,
    archived_by uuid,
    version integer DEFAULT 1 NOT NULL,
    photo_file character varying(64),
    photo_updated_at timestamp with time zone,
    salutation character varying(30),
    street character varying(100),
    house_number character varying(20),
    postal_code character varying(10),
    city character varying(100),
    district character varying(100),
    contract_start date,
    personnel_number character varying(50)
);

CREATE TABLE public.consent_purposes (
    id uuid NOT NULL,
    key character varying(50),
    name character varying(150) NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE public.contact_person_roles (
    person_id uuid NOT NULL,
    role_id uuid NOT NULL
);

CREATE TABLE public.contact_persons (
    id uuid NOT NULL,
    kind character varying(20) NOT NULL,
    title character varying(50),
    first_name character varying(100),
    last_name character varying(100),
    organization character varying(200),
    street character varying(200),
    postal_code character varying(10),
    city character varying(100),
    phone character varying(50),
    mobile character varying(50),
    email character varying(200),
    notes text,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    whatsapp_ok boolean NOT NULL,
    CONSTRAINT ck_contact_persons_kind CHECK (((kind)::text = ANY ((ARRAY['person'::character varying, 'organization'::character varying])::text[]))),
    CONSTRAINT ck_contact_persons_name_present CHECK (((last_name IS NOT NULL) OR (organization IS NOT NULL)))
);

CREATE TABLE public.contact_roles (
    id uuid NOT NULL,
    name character varying(100) NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE public.csv_import_jobs (
    id uuid NOT NULL,
    created_at timestamp with time zone NOT NULL,
    created_by uuid NOT NULL,
    file_sha256 character varying(64) NOT NULL,
    size_bytes integer NOT NULL,
    encoding character varying(20) NOT NULL,
    delimiter character varying(5) NOT NULL,
    date_format character varying(20) NOT NULL,
    clear_empty boolean NOT NULL,
    status character varying(20) NOT NULL,
    strategy character varying(20),
    column_mapping json NOT NULL,
    file_errors json NOT NULL,
    file_warnings json NOT NULL,
    preview_counts json NOT NULL,
    result_counts json,
    executed_at timestamp with time zone,
    executed_by uuid,
    purged_at timestamp with time zone
);

CREATE TABLE public.csv_import_rows (
    id uuid NOT NULL,
    job_id uuid NOT NULL,
    line integer NOT NULL,
    customer_number character varying(50),
    status character varying(20) NOT NULL,
    data json,
    changes json,
    changed_fields json NOT NULL,
    errors json NOT NULL,
    warnings json NOT NULL,
    client_id uuid
);

CREATE TABLE public.departments (
    id uuid NOT NULL,
    name character varying(100) NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE public.doc_categories (
    id uuid NOT NULL,
    name character varying(100) NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE public.documentation_addenda (
    id uuid NOT NULL,
    documentation_id uuid NOT NULL,
    created_at timestamp with time zone NOT NULL,
    author_id uuid NOT NULL,
    text text NOT NULL
);

CREATE TABLE public.documentation_participants (
    id uuid NOT NULL,
    documentation_id uuid NOT NULL,
    client_id uuid NOT NULL,
    "position" integer NOT NULL,
    attendance character varying(20),
    ack_status character varying(20) NOT NULL
);

CREATE TABLE public.documentation_staff (
    documentation_id uuid NOT NULL,
    user_id uuid NOT NULL,
    "position" integer NOT NULL
);

CREATE TABLE public.documentation_versions (
    id uuid NOT NULL,
    documentation_id uuid NOT NULL,
    version_no integer NOT NULL,
    created_at timestamp with time zone NOT NULL,
    created_by uuid NOT NULL,
    kind character varying(20) NOT NULL,
    reason text,
    snapshot json NOT NULL,
    content_hash character varying(64) NOT NULL
);

CREATE TABLE public.documentations (
    id uuid NOT NULL,
    doc_type character varying(20) NOT NULL,
    status character varying(20) NOT NULL,
    author_id uuid NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    service_date date NOT NULL,
    start_time time without time zone,
    end_time time without time zone,
    category_id uuid,
    group_id uuid,
    title character varying(200),
    content text NOT NULL,
    responsible character varying(300),
    materials text,
    lock_version integer DEFAULT 1 NOT NULL,
    version_no integer DEFAULT 0 NOT NULL,
    finalized_at timestamp with time zone,
    finalized_by uuid,
    goal text,
    action_taken text,
    outcome text,
    follow_up text,
    involved_persons text,
    client_ref uuid,
    CONSTRAINT ck_documentations_doc_type CHECK (((doc_type)::text = ANY ((ARRAY['care'::character varying, 'group'::character varying, 'measure'::character varying, 'quick'::character varying])::text[]))),
    CONSTRAINT ck_documentations_quick_only_draft CHECK ((((status)::text = 'draft'::text) OR ((doc_type)::text <> 'quick'::text))),
    CONSTRAINT ck_documentations_status CHECK (((status)::text = ANY ((ARRAY['draft'::character varying, 'final'::character varying, 'corrected'::character varying])::text[])))
);

CREATE TABLE public.message_batches (
    id uuid NOT NULL,
    created_at timestamp with time zone NOT NULL,
    created_by uuid NOT NULL,
    purpose_id uuid NOT NULL,
    template_id uuid NOT NULL,
    template_name character varying(100) NOT NULL,
    body character varying(2048) NOT NULL,
    params json NOT NULL,
    target_kind character varying(10) NOT NULL,
    target_client_id uuid,
    target_group_id uuid,
    CONSTRAINT ck_message_batches_target_kind CHECK (((target_kind)::text = ANY ((ARRAY['client'::character varying, 'group'::character varying])::text[])))
);

CREATE TABLE public.message_recipients (
    id uuid NOT NULL,
    batch_id uuid NOT NULL,
    client_id uuid NOT NULL,
    contact_person_id uuid,
    recipient_name character varying(250) NOT NULL,
    number character varying(20) NOT NULL,
    status character varying(20) NOT NULL,
    provider_message_id character varying(128),
    error_code character varying(100),
    updated_at timestamp with time zone NOT NULL,
    CONSTRAINT ck_message_recipients_status CHECK (((status)::text = ANY ((ARRAY['queued'::character varying, 'sent'::character varying, 'delivered'::character varying, 'read'::character varying, 'failed'::character varying])::text[])))
);

CREATE TABLE public.message_templates (
    id uuid NOT NULL,
    name character varying(100) NOT NULL,
    purpose_id uuid NOT NULL,
    whatsapp_name character varying(100) NOT NULL,
    language character varying(10) NOT NULL,
    body character varying(1024) NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE public.phone_purposes (
    id uuid NOT NULL,
    key character varying(50),
    name character varying(150) NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE public.role_permissions (
    role character varying(30) NOT NULL,
    permission character varying(64) NOT NULL,
    granted_at timestamp with time zone NOT NULL,
    granted_by uuid
);

CREATE TABLE public.signatures (
    id uuid NOT NULL,
    documentation_id uuid NOT NULL,
    version_no integer NOT NULL,
    content_hash character varying(64) NOT NULL,
    signer_kind character varying(20) NOT NULL,
    client_id uuid,
    signer_user_id uuid,
    captured_by uuid NOT NULL,
    captured_at timestamp with time zone NOT NULL,
    pointer_type character varying(10) NOT NULL,
    image_file character varying(64) NOT NULL,
    image_sha256 character varying(64) NOT NULL,
    CONSTRAINT ck_signatures_signer_consistent CHECK (((((signer_kind)::text = 'client'::text) AND (client_id IS NOT NULL) AND (signer_user_id IS NULL)) OR (((signer_kind)::text = 'employee'::text) AND (signer_user_id IS NOT NULL) AND (client_id IS NULL)))),
    CONSTRAINT ck_signatures_signer_kind CHECK (((signer_kind)::text = ANY ((ARRAY['client'::character varying, 'employee'::character varying])::text[])))
);

CREATE TABLE public.user_group_memberships (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    group_id uuid NOT NULL,
    valid_from timestamp with time zone NOT NULL,
    valid_until timestamp with time zone,
    created_at timestamp with time zone NOT NULL,
    created_by uuid
);

CREATE TABLE public.user_roles (
    user_id uuid NOT NULL,
    role character varying(30) NOT NULL,
    granted_at timestamp with time zone NOT NULL,
    granted_by uuid
);

CREATE TABLE public.users (
    id uuid NOT NULL,
    username character varying(150) NOT NULL,
    display_name character varying(200) NOT NULL,
    auth_source character varying(10) NOT NULL,
    directory_id character varying(64),
    password_hash character varying(255),
    is_active boolean NOT NULL,
    last_login_at timestamp with time zone,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    email character varying(254),
    avatar_file character varying(40),
    avatar_updated_at timestamp with time zone,
    must_change_password boolean NOT NULL,
    directory_checked_at timestamp with time zone,
    directory_missing_since timestamp with time zone,
    CONSTRAINT ck_users_auth_source CHECK (((auth_source)::text = ANY ((ARRAY['local'::character varying, 'ldap'::character varying])::text[]))),
    CONSTRAINT ck_users_directory_id_only_ldap CHECK ((((auth_source)::text = 'ldap'::text) OR (directory_id IS NULL)))
);

ALTER TABLE ONLY public.app_settings
    ADD CONSTRAINT pk_app_settings PRIMARY KEY (key);

ALTER TABLE ONLY public.attachments
    ADD CONSTRAINT pk_attachments PRIMARY KEY (id);

ALTER TABLE ONLY public.audit_events
    ADD CONSTRAINT pk_audit_events PRIMARY KEY (id);

ALTER TABLE ONLY public.auth_sessions
    ADD CONSTRAINT pk_auth_sessions PRIMARY KEY (token_hash);

ALTER TABLE ONLY public.care_groups
    ADD CONSTRAINT pk_care_groups PRIMARY KEY (id);

ALTER TABLE ONLY public.client_assignments
    ADD CONSTRAINT pk_client_assignments PRIMARY KEY (id);

ALTER TABLE ONLY public.client_consents
    ADD CONSTRAINT pk_client_consents PRIMARY KEY (id);

ALTER TABLE ONLY public.client_contacts
    ADD CONSTRAINT pk_client_contacts PRIMARY KEY (id);

ALTER TABLE ONLY public.client_doc_types
    ADD CONSTRAINT pk_client_doc_types PRIMARY KEY (id);

ALTER TABLE ONLY public.client_documents
    ADD CONSTRAINT pk_client_documents PRIMARY KEY (id);

ALTER TABLE ONLY public.client_favorites
    ADD CONSTRAINT pk_client_favorites PRIMARY KEY (user_id, client_id);

ALTER TABLE ONLY public.client_group_memberships
    ADD CONSTRAINT pk_client_group_memberships PRIMARY KEY (id);

ALTER TABLE ONLY public.client_history
    ADD CONSTRAINT pk_client_history PRIMARY KEY (id);

ALTER TABLE ONLY public.client_notes
    ADD CONSTRAINT pk_client_notes PRIMARY KEY (id);

ALTER TABLE ONLY public.client_phone_purposes
    ADD CONSTRAINT pk_client_phone_purposes PRIMARY KEY (phone_id, purpose_id);

ALTER TABLE ONLY public.client_phones
    ADD CONSTRAINT pk_client_phones PRIMARY KEY (id);

ALTER TABLE ONLY public.clients
    ADD CONSTRAINT pk_clients PRIMARY KEY (id);

ALTER TABLE ONLY public.consent_purposes
    ADD CONSTRAINT pk_consent_purposes PRIMARY KEY (id);

ALTER TABLE ONLY public.contact_person_roles
    ADD CONSTRAINT pk_contact_person_roles PRIMARY KEY (person_id, role_id);

ALTER TABLE ONLY public.contact_persons
    ADD CONSTRAINT pk_contact_persons PRIMARY KEY (id);

ALTER TABLE ONLY public.contact_roles
    ADD CONSTRAINT pk_contact_roles PRIMARY KEY (id);

ALTER TABLE ONLY public.csv_import_jobs
    ADD CONSTRAINT pk_csv_import_jobs PRIMARY KEY (id);

ALTER TABLE ONLY public.csv_import_rows
    ADD CONSTRAINT pk_csv_import_rows PRIMARY KEY (id);

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT pk_departments PRIMARY KEY (id);

ALTER TABLE ONLY public.doc_categories
    ADD CONSTRAINT pk_doc_categories PRIMARY KEY (id);

ALTER TABLE ONLY public.documentation_addenda
    ADD CONSTRAINT pk_documentation_addenda PRIMARY KEY (id);

ALTER TABLE ONLY public.documentation_participants
    ADD CONSTRAINT pk_documentation_participants PRIMARY KEY (id);

ALTER TABLE ONLY public.documentation_staff
    ADD CONSTRAINT pk_documentation_staff PRIMARY KEY (documentation_id, user_id);

ALTER TABLE ONLY public.documentation_versions
    ADD CONSTRAINT pk_documentation_versions PRIMARY KEY (id);

ALTER TABLE ONLY public.documentations
    ADD CONSTRAINT pk_documentations PRIMARY KEY (id);

ALTER TABLE ONLY public.message_batches
    ADD CONSTRAINT pk_message_batches PRIMARY KEY (id);

ALTER TABLE ONLY public.message_recipients
    ADD CONSTRAINT pk_message_recipients PRIMARY KEY (id);

ALTER TABLE ONLY public.message_templates
    ADD CONSTRAINT pk_message_templates PRIMARY KEY (id);

ALTER TABLE ONLY public.phone_purposes
    ADD CONSTRAINT pk_phone_purposes PRIMARY KEY (id);

ALTER TABLE ONLY public.role_permissions
    ADD CONSTRAINT pk_role_permissions PRIMARY KEY (role, permission);

ALTER TABLE ONLY public.signatures
    ADD CONSTRAINT pk_signatures PRIMARY KEY (id);

ALTER TABLE ONLY public.user_group_memberships
    ADD CONSTRAINT pk_user_group_memberships PRIMARY KEY (id);

ALTER TABLE ONLY public.user_roles
    ADD CONSTRAINT pk_user_roles PRIMARY KEY (user_id, role);

ALTER TABLE ONLY public.users
    ADD CONSTRAINT pk_users PRIMARY KEY (id);

ALTER TABLE ONLY public.care_groups
    ADD CONSTRAINT uq_care_groups_name UNIQUE (name);

ALTER TABLE ONLY public.client_doc_types
    ADD CONSTRAINT uq_client_doc_types_name UNIQUE (name);

ALTER TABLE ONLY public.clients
    ADD CONSTRAINT uq_clients_customer_number UNIQUE (customer_number);

ALTER TABLE ONLY public.consent_purposes
    ADD CONSTRAINT uq_consent_purposes_key UNIQUE (key);

ALTER TABLE ONLY public.consent_purposes
    ADD CONSTRAINT uq_consent_purposes_name UNIQUE (name);

ALTER TABLE ONLY public.contact_roles
    ADD CONSTRAINT uq_contact_roles_name UNIQUE (name);

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT uq_departments_name UNIQUE (name);

ALTER TABLE ONLY public.doc_categories
    ADD CONSTRAINT uq_doc_categories_name UNIQUE (name);

ALTER TABLE ONLY public.documentation_participants
    ADD CONSTRAINT uq_doc_participant UNIQUE (documentation_id, client_id);

ALTER TABLE ONLY public.documentation_versions
    ADD CONSTRAINT uq_doc_version UNIQUE (documentation_id, version_no);

ALTER TABLE ONLY public.message_templates
    ADD CONSTRAINT uq_message_templates_name UNIQUE (name);

ALTER TABLE ONLY public.phone_purposes
    ADD CONSTRAINT uq_phone_purposes_key UNIQUE (key);

ALTER TABLE ONLY public.phone_purposes
    ADD CONSTRAINT uq_phone_purposes_name UNIQUE (name);

ALTER TABLE ONLY public.signatures
    ADD CONSTRAINT uq_signature_client UNIQUE (documentation_id, version_no, client_id);

ALTER TABLE ONLY public.signatures
    ADD CONSTRAINT uq_signature_employee UNIQUE (documentation_id, version_no, signer_user_id);

ALTER TABLE ONLY public.users
    ADD CONSTRAINT uq_users_directory_id UNIQUE (directory_id);

ALTER TABLE ONLY public.users
    ADD CONSTRAINT uq_users_username UNIQUE (username);

CREATE INDEX ix_attachments_documentation ON public.attachments USING btree (documentation_id);

CREATE INDEX ix_audit_events_entity ON public.audit_events USING btree (entity, entity_id);

CREATE INDEX ix_audit_events_occurred_at ON public.audit_events USING btree (occurred_at);

CREATE INDEX ix_auth_sessions_user_id ON public.auth_sessions USING btree (user_id);

CREATE INDEX ix_client_assignments_client ON public.client_assignments USING btree (client_id);

CREATE INDEX ix_client_assignments_user ON public.client_assignments USING btree (user_id);

CREATE INDEX ix_client_consents_client ON public.client_consents USING btree (client_id, purpose_id);

CREATE INDEX ix_client_contacts_client ON public.client_contacts USING btree (client_id);

CREATE INDEX ix_client_contacts_person ON public.client_contacts USING btree (person_id);

CREATE INDEX ix_client_documents_client ON public.client_documents USING btree (client_id, status);

CREATE INDEX ix_client_group_memberships_client ON public.client_group_memberships USING btree (client_id);

CREATE INDEX ix_client_group_memberships_group ON public.client_group_memberships USING btree (group_id);

CREATE INDEX ix_client_history_client ON public.client_history USING btree (client_id, changed_at);

CREATE INDEX ix_client_notes_client ON public.client_notes USING btree (client_id, status);

CREATE INDEX ix_client_phones_client ON public.client_phones USING btree (client_id, status);

CREATE INDEX ix_contact_persons_last_name ON public.contact_persons USING btree (last_name);

CREATE INDEX ix_csv_import_jobs_created_at ON public.csv_import_jobs USING btree (created_at);

CREATE INDEX ix_csv_import_rows_job ON public.csv_import_rows USING btree (job_id, line);

CREATE INDEX ix_documentation_addenda_doc ON public.documentation_addenda USING btree (documentation_id, created_at);

CREATE INDEX ix_documentation_participants_client ON public.documentation_participants USING btree (client_id);

CREATE INDEX ix_documentations_author_status ON public.documentations USING btree (author_id, status);

CREATE INDEX ix_documentations_service_date ON public.documentations USING btree (service_date);

CREATE INDEX ix_message_batches_created ON public.message_batches USING btree (created_by, created_at);

CREATE INDEX ix_message_recipients_batch ON public.message_recipients USING btree (batch_id);

CREATE INDEX ix_message_recipients_provider ON public.message_recipients USING btree (provider_message_id);

CREATE INDEX ix_signatures_documentation ON public.signatures USING btree (documentation_id, version_no);

CREATE INDEX ix_user_group_memberships_group ON public.user_group_memberships USING btree (group_id);

CREATE INDEX ix_user_group_memberships_user ON public.user_group_memberships USING btree (user_id);

CREATE UNIQUE INDEX uq_documentations_author_client_ref ON public.documentations USING btree (author_id, client_ref);

CREATE TRIGGER audit_events_append_only BEFORE DELETE OR UPDATE ON public.audit_events FOR EACH ROW EXECUTE FUNCTION public.audit_events_append_only();

CREATE TRIGGER client_history_append_only BEFORE DELETE OR UPDATE ON public.client_history FOR EACH ROW EXECUTE FUNCTION public.client_history_append_only();

CREATE TRIGGER documentation_addenda_append_only BEFORE DELETE OR UPDATE ON public.documentation_addenda FOR EACH ROW EXECUTE FUNCTION public.forbid_update_delete();

CREATE TRIGGER documentation_versions_append_only BEFORE DELETE OR UPDATE ON public.documentation_versions FOR EACH ROW EXECUTE FUNCTION public.forbid_update_delete();

CREATE TRIGGER signatures_append_only BEFORE DELETE OR UPDATE ON public.signatures FOR EACH ROW EXECUTE FUNCTION public.forbid_update_delete();

ALTER TABLE ONLY public.app_settings
    ADD CONSTRAINT fk_app_settings_updated_by_users FOREIGN KEY (updated_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.attachments
    ADD CONSTRAINT fk_attachments_documentation_id_documentations FOREIGN KEY (documentation_id) REFERENCES public.documentations(id);

ALTER TABLE ONLY public.attachments
    ADD CONSTRAINT fk_attachments_removed_by_users FOREIGN KEY (removed_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.attachments
    ADD CONSTRAINT fk_attachments_uploaded_by_users FOREIGN KEY (uploaded_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.auth_sessions
    ADD CONSTRAINT fk_auth_sessions_user_id_users FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.care_groups
    ADD CONSTRAINT fk_care_groups_department_id_departments FOREIGN KEY (department_id) REFERENCES public.departments(id);

ALTER TABLE ONLY public.client_assignments
    ADD CONSTRAINT fk_client_assignments_client_id_clients FOREIGN KEY (client_id) REFERENCES public.clients(id);

ALTER TABLE ONLY public.client_assignments
    ADD CONSTRAINT fk_client_assignments_created_by_users FOREIGN KEY (created_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.client_assignments
    ADD CONSTRAINT fk_client_assignments_user_id_users FOREIGN KEY (user_id) REFERENCES public.users(id);

ALTER TABLE ONLY public.client_consents
    ADD CONSTRAINT fk_client_consents_client_id_clients FOREIGN KEY (client_id) REFERENCES public.clients(id);

ALTER TABLE ONLY public.client_consents
    ADD CONSTRAINT fk_client_consents_created_by_users FOREIGN KEY (created_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.client_consents
    ADD CONSTRAINT fk_client_consents_document_id_client_documents FOREIGN KEY (document_id) REFERENCES public.client_documents(id);

ALTER TABLE ONLY public.client_consents
    ADD CONSTRAINT fk_client_consents_purpose_id_consent_purposes FOREIGN KEY (purpose_id) REFERENCES public.consent_purposes(id);

ALTER TABLE ONLY public.client_consents
    ADD CONSTRAINT fk_client_consents_revoked_by_users FOREIGN KEY (revoked_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.client_contacts
    ADD CONSTRAINT fk_client_contacts_client_id_clients FOREIGN KEY (client_id) REFERENCES public.clients(id);

ALTER TABLE ONLY public.client_contacts
    ADD CONSTRAINT fk_client_contacts_created_by_users FOREIGN KEY (created_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.client_contacts
    ADD CONSTRAINT fk_client_contacts_person_id_contact_persons FOREIGN KEY (person_id) REFERENCES public.contact_persons(id);

ALTER TABLE ONLY public.client_contacts
    ADD CONSTRAINT fk_client_contacts_role_id_contact_roles FOREIGN KEY (role_id) REFERENCES public.contact_roles(id);

ALTER TABLE ONLY public.client_contacts
    ADD CONSTRAINT fk_client_contacts_updated_by_users FOREIGN KEY (updated_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.client_documents
    ADD CONSTRAINT fk_client_documents_archived_by_users FOREIGN KEY (archived_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.client_documents
    ADD CONSTRAINT fk_client_documents_client_id_clients FOREIGN KEY (client_id) REFERENCES public.clients(id);

ALTER TABLE ONLY public.client_documents
    ADD CONSTRAINT fk_client_documents_doc_type_id_client_doc_types FOREIGN KEY (doc_type_id) REFERENCES public.client_doc_types(id);

ALTER TABLE ONLY public.client_documents
    ADD CONSTRAINT fk_client_documents_uploaded_by_users FOREIGN KEY (uploaded_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.client_favorites
    ADD CONSTRAINT fk_client_favorites_client_id_clients FOREIGN KEY (client_id) REFERENCES public.clients(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.client_favorites
    ADD CONSTRAINT fk_client_favorites_user_id_users FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.client_group_memberships
    ADD CONSTRAINT fk_client_group_memberships_client_id_clients FOREIGN KEY (client_id) REFERENCES public.clients(id);

ALTER TABLE ONLY public.client_group_memberships
    ADD CONSTRAINT fk_client_group_memberships_created_by_users FOREIGN KEY (created_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.client_group_memberships
    ADD CONSTRAINT fk_client_group_memberships_group_id_care_groups FOREIGN KEY (group_id) REFERENCES public.care_groups(id);

ALTER TABLE ONLY public.client_history
    ADD CONSTRAINT fk_client_history_changed_by_users FOREIGN KEY (changed_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.client_history
    ADD CONSTRAINT fk_client_history_client_id_clients FOREIGN KEY (client_id) REFERENCES public.clients(id);

ALTER TABLE ONLY public.client_history
    ADD CONSTRAINT fk_client_history_import_job_id_csv_import_jobs FOREIGN KEY (import_job_id) REFERENCES public.csv_import_jobs(id);

ALTER TABLE ONLY public.client_notes
    ADD CONSTRAINT fk_client_notes_archived_by_users FOREIGN KEY (archived_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.client_notes
    ADD CONSTRAINT fk_client_notes_client_id_clients FOREIGN KEY (client_id) REFERENCES public.clients(id);

ALTER TABLE ONLY public.client_notes
    ADD CONSTRAINT fk_client_notes_created_by_users FOREIGN KEY (created_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.client_notes
    ADD CONSTRAINT fk_client_notes_updated_by_users FOREIGN KEY (updated_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.client_phone_purposes
    ADD CONSTRAINT fk_client_phone_purposes_phone_id_client_phones FOREIGN KEY (phone_id) REFERENCES public.client_phones(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.client_phone_purposes
    ADD CONSTRAINT fk_client_phone_purposes_purpose_id_phone_purposes FOREIGN KEY (purpose_id) REFERENCES public.phone_purposes(id);

ALTER TABLE ONLY public.client_phones
    ADD CONSTRAINT fk_client_phones_client_id_clients FOREIGN KEY (client_id) REFERENCES public.clients(id);

ALTER TABLE ONLY public.client_phones
    ADD CONSTRAINT fk_client_phones_created_by_users FOREIGN KEY (created_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.clients
    ADD CONSTRAINT fk_clients_archived_by_users FOREIGN KEY (archived_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.contact_person_roles
    ADD CONSTRAINT fk_contact_person_roles_person_id_contact_persons FOREIGN KEY (person_id) REFERENCES public.contact_persons(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.contact_person_roles
    ADD CONSTRAINT fk_contact_person_roles_role_id_contact_roles FOREIGN KEY (role_id) REFERENCES public.contact_roles(id);

ALTER TABLE ONLY public.csv_import_jobs
    ADD CONSTRAINT fk_csv_import_jobs_created_by_users FOREIGN KEY (created_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.csv_import_jobs
    ADD CONSTRAINT fk_csv_import_jobs_executed_by_users FOREIGN KEY (executed_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.csv_import_rows
    ADD CONSTRAINT fk_csv_import_rows_client_id_clients FOREIGN KEY (client_id) REFERENCES public.clients(id);

ALTER TABLE ONLY public.csv_import_rows
    ADD CONSTRAINT fk_csv_import_rows_job_id_csv_import_jobs FOREIGN KEY (job_id) REFERENCES public.csv_import_jobs(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.documentation_addenda
    ADD CONSTRAINT fk_documentation_addenda_author_id_users FOREIGN KEY (author_id) REFERENCES public.users(id);

ALTER TABLE ONLY public.documentation_addenda
    ADD CONSTRAINT fk_documentation_addenda_documentation_id_documentations FOREIGN KEY (documentation_id) REFERENCES public.documentations(id);

ALTER TABLE ONLY public.documentation_participants
    ADD CONSTRAINT fk_documentation_participants_client_id_clients FOREIGN KEY (client_id) REFERENCES public.clients(id);

ALTER TABLE ONLY public.documentation_participants
    ADD CONSTRAINT fk_documentation_participants_documentation_id_documentations FOREIGN KEY (documentation_id) REFERENCES public.documentations(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.documentation_staff
    ADD CONSTRAINT fk_documentation_staff_documentation_id_documentations FOREIGN KEY (documentation_id) REFERENCES public.documentations(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.documentation_staff
    ADD CONSTRAINT fk_documentation_staff_user_id_users FOREIGN KEY (user_id) REFERENCES public.users(id);

ALTER TABLE ONLY public.documentation_versions
    ADD CONSTRAINT fk_documentation_versions_created_by_users FOREIGN KEY (created_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.documentation_versions
    ADD CONSTRAINT fk_documentation_versions_documentation_id_documentations FOREIGN KEY (documentation_id) REFERENCES public.documentations(id);

ALTER TABLE ONLY public.documentations
    ADD CONSTRAINT fk_documentations_author_id_users FOREIGN KEY (author_id) REFERENCES public.users(id);

ALTER TABLE ONLY public.documentations
    ADD CONSTRAINT fk_documentations_category_id_doc_categories FOREIGN KEY (category_id) REFERENCES public.doc_categories(id);

ALTER TABLE ONLY public.documentations
    ADD CONSTRAINT fk_documentations_finalized_by_users FOREIGN KEY (finalized_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.documentations
    ADD CONSTRAINT fk_documentations_group_id_care_groups FOREIGN KEY (group_id) REFERENCES public.care_groups(id);

ALTER TABLE ONLY public.message_batches
    ADD CONSTRAINT fk_message_batches_created_by_users FOREIGN KEY (created_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.message_batches
    ADD CONSTRAINT fk_message_batches_purpose_id_phone_purposes FOREIGN KEY (purpose_id) REFERENCES public.phone_purposes(id);

ALTER TABLE ONLY public.message_batches
    ADD CONSTRAINT fk_message_batches_target_client_id_clients FOREIGN KEY (target_client_id) REFERENCES public.clients(id);

ALTER TABLE ONLY public.message_batches
    ADD CONSTRAINT fk_message_batches_target_group_id_care_groups FOREIGN KEY (target_group_id) REFERENCES public.care_groups(id);

ALTER TABLE ONLY public.message_batches
    ADD CONSTRAINT fk_message_batches_template_id_message_templates FOREIGN KEY (template_id) REFERENCES public.message_templates(id);

ALTER TABLE ONLY public.message_recipients
    ADD CONSTRAINT fk_message_recipients_batch_id_message_batches FOREIGN KEY (batch_id) REFERENCES public.message_batches(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.message_recipients
    ADD CONSTRAINT fk_message_recipients_client_id_clients FOREIGN KEY (client_id) REFERENCES public.clients(id);

ALTER TABLE ONLY public.message_recipients
    ADD CONSTRAINT fk_message_recipients_contact_person_id_contact_persons FOREIGN KEY (contact_person_id) REFERENCES public.contact_persons(id);

ALTER TABLE ONLY public.message_templates
    ADD CONSTRAINT fk_message_templates_purpose_id_phone_purposes FOREIGN KEY (purpose_id) REFERENCES public.phone_purposes(id);

ALTER TABLE ONLY public.role_permissions
    ADD CONSTRAINT fk_role_permissions_granted_by_users FOREIGN KEY (granted_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.signatures
    ADD CONSTRAINT fk_signatures_captured_by_users FOREIGN KEY (captured_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.signatures
    ADD CONSTRAINT fk_signatures_client_id_clients FOREIGN KEY (client_id) REFERENCES public.clients(id);

ALTER TABLE ONLY public.signatures
    ADD CONSTRAINT fk_signatures_documentation_id_documentations FOREIGN KEY (documentation_id) REFERENCES public.documentations(id);

ALTER TABLE ONLY public.signatures
    ADD CONSTRAINT fk_signatures_signer_user_id_users FOREIGN KEY (signer_user_id) REFERENCES public.users(id);

ALTER TABLE ONLY public.user_group_memberships
    ADD CONSTRAINT fk_user_group_memberships_created_by_users FOREIGN KEY (created_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.user_group_memberships
    ADD CONSTRAINT fk_user_group_memberships_group_id_care_groups FOREIGN KEY (group_id) REFERENCES public.care_groups(id);

ALTER TABLE ONLY public.user_group_memberships
    ADD CONSTRAINT fk_user_group_memberships_user_id_users FOREIGN KEY (user_id) REFERENCES public.users(id);

ALTER TABLE ONLY public.user_roles
    ADD CONSTRAINT fk_user_roles_granted_by_users FOREIGN KEY (granted_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.user_roles
    ADD CONSTRAINT fk_user_roles_user_id_users FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;
