// Generated from contracts/bank_agent.yaml by console/scripts/generate-client.mjs.
// Do not edit by hand: change the contract, then run npm run generate.

export interface paths {
    "/v1/auth/login": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Exchange email and password for a short-lived access token */
        post: operations["login"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/auth/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The authenticated user and bank */
        get: operations["getCurrentUser"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/facilities": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Credit lines this bank extends, with loan counts by state */
        get: operations["listFacilities"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/tapes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Tape submissions, newest first */
        get: operations["listTapes"];
        put?: never;
        /**
         * Upload a lender loan file (back book, pledge or release)
         * @description Stores the file fingerprint and every raw row in one transaction, then
         *     returns 202. Cleaning, local checks, tokenisation and registry
         *     submission run in the background; poll `GET /v1/tapes/{submission_id}`.
         *     Limits: 5 MiB, 20,000 data rows, 64 columns, 512 characters per cell,
         *     UTF-8 only. A RELEASE upload requires CREDIT_OFFICER.
         */
        post: operations["uploadTape"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/tapes/{submission_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One tape submission with stage, counts and stage history */
        get: operations["getTape"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/tapes/{submission_id}/items": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Per row outcome of a tape (review list included) */
        get: operations["listTapeItems"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/tapes/{submission_id}/retry": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Resume a FAILED submission from the stage where it failed */
        post: operations["retryTape"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/releases": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Release locked loans by ID (console friendly alternative to a RELEASE file)
         * @description Creates a RELEASE submission with source API_INSTRUCTION that runs through the same pipeline.
         */
        post: operations["createRelease"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/loans": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** This bank's loans */
        get: operations["listLoans"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/loans/search": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Find loans by VIN or lender loan number (values in the body, never in the URL) */
        post: operations["searchLoans"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/loans/{loan_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One loan */
        get: operations["getLoan"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/loans/{loan_id}/lineage": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Everything this loan's current state rests on
         * @description Raw row, cleaning issues, local checks with evidence, tokens (codes only), registry request and result, certificate, alerts and audit entries.
         */
        get: operations["getLoanLineage"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/loans/{loan_id}/resubmit": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Submit a CONFLICT loan again after every one of its cases was cleared */
        post: operations["resubmitLoan"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/alerts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Alerts on this bank's own loans */
        get: operations["listAlerts"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/alerts/{alert_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One alert */
        get: operations["getAlert"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/alerts/{alert_id}/review": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Start a review, or record the bank's position on the case
         * @description START_REVIEW moves NEW to REVIEWING (ANALYST or CREDIT_OFFICER).
         *     SUBMIT_POSITION (CREDIT_OFFICER only, alert must be REVIEWING) sends
         *     the bank's position to the registry. The alert becomes CLEARED or
         *     ESCALATED only when the registry reports the case outcome. `note` stays
         *     inside the bank and is never sent to the registry or written to logs.
         */
        post: operations["reviewAlert"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/certificates": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Registry certificates this bank has received and verified */
        get: operations["listCertificates"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/certificates/{certificate_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One certificate with its signed body */
        get: operations["getCertificate"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/integrity": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** What this bank has verified about the registry and about its own records */
        get: operations["getIntegrity"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/integrity/verify": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Re-verify everything from the start and store the result
         * @description Recomputes the audit log hash chain, raw row hashes, every stored certificate signature, every stored checkpoint signature and the registry hash chain from seq 1.
         */
        post: operations["runDeepVerification"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/registry/sync": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Pull and process pending registry messages now (alerts, case updates, checkpoints) */
        post: operations["syncRegistry"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/audit-log": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Hash chained record of every user and system action in this bank */
        get: operations["listAuditLog"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/users": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Users of this bank's agent */
        get: operations["listUsers"];
        put?: never;
        /** Create a user */
        post: operations["createUser"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/users/{user_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Change a user's name, role, active flag or password
         * @description Any change to role, active or password invalidates that user's existing tokens. The last active ADMIN cannot be deactivated or demoted (409 LAST_ADMIN).
         */
        patch: operations["updateUser"];
        trace?: never;
    };
    "/healthz": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Liveness (no dependencies checked) */
        get: operations["liveness"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/readyz": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Readiness (database reachable and migrated to head) */
        get: operations["readiness"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** @enum {string} */
        Role: "ANALYST" | "CREDIT_OFFICER" | "ADMIN";
        /** @enum {string} */
        TapeKind: "BACK_BOOK" | "PLEDGE" | "RELEASE";
        /** @enum {string} */
        TapeStatus: "RECEIVED" | "CLEANED" | "CHECKED" | "TOKENIZED" | "SUBMITTED" | "COMPLETED" | "FAILED";
        /** @enum {string} */
        TapeSource: "FILE_UPLOAD" | "API_INSTRUCTION";
        /** @enum {string} */
        FailureCode: "OUTSIDE_RECORDS_UNAVAILABLE" | "OUTSIDE_RECORDS_REJECTED" | "KEY_HOLDER_UNAVAILABLE" | "KEY_HOLDER_REJECTED" | "KEY_VERSION_MISMATCH" | "REGISTRY_UNAVAILABLE" | "REGISTRY_REJECTED_REQUEST" | "CERTIFICATE_INVALID" | "REGISTRY_INTEGRITY_BROKEN" | "INTERNAL_ERROR";
        /** @enum {string} */
        LoanState: "PENDING" | "HELD_LOCAL" | "LOCKED" | "CONFLICT" | "RELEASED";
        /** @enum {string} */
        RowDisposition: "ACCEPTED_NEW" | "ACCEPTED_REPRESENTED" | "ALREADY_LOCKED" | "RELEASE_REQUESTED" | "REJECTED";
        /** @enum {string} */
        CheckType: "TITLE_EXISTS" | "LIENHOLDER_MATCH" | "PAYMENTS_RECEIVED" | "CONTRACT_PRESENT";
        /** @enum {string} */
        CheckOutcome: "PASS" | "FAIL" | "UNKNOWN";
        /** @enum {string} */
        TokenKind: "ASSET" | "VIN" | "BORROWER" | "AMOUNT_EXACT" | "AMOUNT_100" | "AMOUNT_1000" | "DATE_DAY" | "DATE_MONTH";
        /** @enum {string} */
        MatchKind: "EXACT" | "LIKELY";
        /** @enum {string} */
        MatchBasis: "ASSET" | "FIELDS";
        /** @enum {string} */
        AlertStatus: "NEW" | "REVIEWING" | "CLEARED" | "ESCALATED";
        /** @enum {string} */
        CaseStatus: "OPEN" | "CLEARED_DATA_ERROR" | "CLEARED_LATE_RELEASE" | "CONFIRMED";
        /** @enum {string} */
        RegistryItemResult: "LOCKED" | "CONFLICT" | "RELEASED" | "REJECTED";
        /** @enum {string} */
        IntegrityStatus: "OK" | "BROKEN" | "NOT_VERIFIED";
        /** @description Upper snake case machine code. The full list for each field is in docs/layer1/SPEC.md. */
        Code: string;
        Hash: string;
        Vin: string;
        LoginRequest: {
            /** Format: email */
            email: string;
            password: string;
        };
        BankInfo: {
            bank_code: string;
            bank_name: string;
        };
        User: {
            /** Format: uuid */
            user_id: string;
            /** Format: email */
            email: string;
            display_name: string;
            role: components["schemas"]["Role"];
            active: boolean;
            /** Format: date-time */
            created_at: string;
        };
        Session: {
            user: components["schemas"]["User"];
            bank: components["schemas"]["BankInfo"];
        };
        LoginResponse: {
            access_token: string;
            /** @enum {string} */
            token_type: "Bearer";
            /** @description Seconds until the token expires (900). */
            expires_in: number;
            user: components["schemas"]["User"];
            bank: components["schemas"]["BankInfo"];
        };
        UserCreate: {
            /** Format: email */
            email: string;
            display_name: string;
            role: components["schemas"]["Role"];
            password: string;
        };
        UserUpdate: {
            display_name?: string;
            role?: components["schemas"]["Role"];
            active?: boolean;
            password?: string;
        };
        UserPage: {
            items: components["schemas"]["User"][];
            total: number;
            limit: number;
            offset: number;
        };
        Lender: {
            /** Format: uuid */
            lender_id: string;
            legal_name: string;
            lei: string;
        };
        LoanStateCounts: {
            PENDING: number;
            HELD_LOCAL: number;
            LOCKED: number;
            CONFLICT: number;
            RELEASED: number;
        };
        Facility: {
            /** Format: uuid */
            facility_id: string;
            /** @description Stable human readable key, for example NORTHGATE-SUMMIT. */
            code: string;
            name: string;
            lender: components["schemas"]["Lender"];
            credit_limit_cents: number;
            advance_rate_bps: number;
            /** @enum {string} */
            status: "ACTIVE" | "SUSPENDED" | "CLOSED";
            /** Format: date */
            opened_on: string;
            loan_counts: components["schemas"]["LoanStateCounts"];
            /** @description Sum of current_balance_cents over LOCKED loans. */
            locked_balance_cents: number;
        };
        FacilityPage: {
            items: components["schemas"]["Facility"][];
            total: number;
            limit: number;
            offset: number;
        };
        TapeUpload: {
            /** Format: uuid */
            facility_id: string;
            kind: components["schemas"]["TapeKind"];
            /**
             * Format: date
             * @description Cut-off date of the tape. All local check windows are measured from this date.
             */
            as_of_date: string;
            /**
             * Format: binary
             * @description CSV, UTF-8 (BOM allowed), comma separated, first row is the header.
             */
            file: string;
        };
        TapeCounts: {
            rows: number;
            rows_rejected: number;
            /** @description Rows with at least one FIXED issue and no REJECTED issue. */
            rows_fixed: number;
            loans_accepted: number;
            loans_held_local: number;
            /** @description Items that actually left the bank for the registry. */
            items_submitted: number;
            items_locked: number;
            items_conflict: number;
            items_released: number;
            items_rejected: number;
        };
        StageEntry: {
            status: components["schemas"]["TapeStatus"];
            /** Format: date-time */
            at: string;
        };
        TapeSubmission: {
            /** Format: uuid */
            submission_id: string;
            /** Format: uuid */
            facility_id: string;
            kind: components["schemas"]["TapeKind"];
            source: components["schemas"]["TapeSource"];
            file_name: string;
            file_sha256: components["schemas"]["Hash"];
            /** Format: date */
            as_of_date: string;
            row_count: number;
            status: components["schemas"]["TapeStatus"];
            /** @description The stage that was being attempted when the submission failed. */
            failed_stage: components["schemas"]["TapeStatus"] | null;
            failure_code: components["schemas"]["FailureCode"] | null;
            /** @description Failed attempts at the current stage. */
            attempts: number;
            /** Format: uuid */
            uploaded_by: string;
            /** Format: date-time */
            uploaded_at: string;
            /** Format: date-time */
            updated_at: string;
            /** Format: date-time */
            completed_at: string | null;
            counts: components["schemas"]["TapeCounts"];
            stage_history: components["schemas"]["StageEntry"][];
        };
        TapeSubmissionPage: {
            items: components["schemas"]["TapeSubmission"][];
            total: number;
            limit: number;
            offset: number;
        };
        CleaningIssue: {
            /** Format: uuid */
            issue_id: string;
            /** @description Canonical field name, or `row` for whole row problems. */
            field: string;
            problem: components["schemas"]["Code"];
            /** @enum {string} */
            action: "FIXED" | "REJECTED";
        };
        CheckSummary: {
            check_type: components["schemas"]["CheckType"];
            result: components["schemas"]["CheckOutcome"];
            reason_code: components["schemas"]["Code"];
        };
        RegistryItemOutcome: {
            /** Format: uuid */
            request_id: string;
            /** @description Null while the request has not been answered. */
            result: components["schemas"]["RegistryItemResult"] | null;
            match_kind: components["schemas"]["MatchKind"] | null;
            match_basis: components["schemas"]["MatchBasis"] | null;
            kinds_matched: components["schemas"]["TokenKind"][];
            /** Format: uuid */
            registry_case_id: string | null;
            /** Format: uuid */
            certificate_id: string | null;
        };
        TapeItem: {
            /** @description 1 is the first data row after the header. */
            row_number: number;
            /** Format: uuid */
            raw_id: string;
            disposition: components["schemas"]["RowDisposition"];
            /** Format: uuid */
            loan_id: string | null;
            loan_state: components["schemas"]["LoanState"] | null;
            issues: components["schemas"]["CleaningIssue"][];
            checks: components["schemas"]["CheckSummary"][];
            /** @description Null when nothing about this row left the bank. */
            registry: components["schemas"]["RegistryItemOutcome"] | null;
        };
        TapeItemPage: {
            items: components["schemas"]["TapeItem"][];
            total: number;
            limit: number;
            offset: number;
        };
        ReleaseRequest: {
            /** Format: uuid */
            facility_id: string;
            loan_ids: string[];
            /** Format: date */
            as_of_date: string;
        };
        Loan: {
            /** Format: uuid */
            loan_id: string;
            /** Format: uuid */
            facility_id: string;
            /** Format: uuid */
            first_submission_id: string;
            lender_loan_number: string;
            vin: components["schemas"]["Vin"];
            borrower_ref: string;
            /** Format: date */
            origination_date: string;
            original_amount_cents: number;
            current_balance_cents: number;
            state: components["schemas"]["LoanState"];
            /** Format: date-time */
            updated_at: string;
            /** @description Alerts on this loan in NEW or REVIEWING. */
            open_alert_count: number;
        };
        LoanPage: {
            items: components["schemas"]["Loan"][];
            total: number;
            limit: number;
            offset: number;
        };
        LoanSearchRequest: {
            vin?: components["schemas"]["Vin"];
            lender_loan_number?: string;
        };
        Alert: {
            /** Format: uuid */
            alert_id: string;
            /** Format: uuid */
            registry_case_id: string;
            /** Format: uuid */
            loan_id: string;
            /**
             * @description HOLDER means this bank holds the lock. CLAIMANT means this bank's pledge was not locked.
             * @enum {string}
             */
            role: "HOLDER" | "CLAIMANT";
            match_kind: components["schemas"]["MatchKind"];
            match_basis: components["schemas"]["MatchBasis"];
            kinds_matched: components["schemas"]["TokenKind"][];
            kinds_not_matched: components["schemas"]["TokenKind"][];
            /** @description Plain language explanation naming the rule and the fields. Contains no loan value. */
            explanation_text: string;
            /** @enum {string} */
            explanation_source: "TEMPLATE" | "MODEL";
            status: components["schemas"]["AlertStatus"];
            case_status: components["schemas"]["CaseStatus"];
            /** @enum {string|null} */
            bank_position: "DATA_ERROR" | "CONFIRMED_DOUBLE_PLEDGE" | null;
            note: string | null;
            /** Format: date-time */
            received_at: string;
            /** Format: uuid */
            reviewed_by: string | null;
            /** Format: date-time */
            reviewed_at: string | null;
        };
        AlertPage: {
            items: components["schemas"]["Alert"][];
            total: number;
            limit: number;
            offset: number;
        };
        AlertReviewRequest: {
            /** @enum {string} */
            action: "START_REVIEW" | "SUBMIT_POSITION";
            /**
             * @description Required with SUBMIT_POSITION, forbidden with START_REVIEW.
             * @enum {string}
             */
            position?: "DATA_ERROR" | "CONFIRMED_DOUBLE_PLEDGE";
            note?: string;
        };
        CertificateSummary: {
            checked: number;
            locked: number;
            held: number;
            released: number;
            rejected: number;
        };
        Certificate: {
            /** Format: uuid */
            certificate_id: string;
            /**
             * Format: uuid
             * @description The bank's registry request this certificate answers.
             */
            request_id: string;
            /**
             * Format: uuid
             * @description The bank's tape submission.
             */
            submission_id: string;
            /** Format: uuid */
            registry_submission_id: string;
            kind: components["schemas"]["TapeKind"];
            as_of_seq: number;
            /** Format: date-time */
            issued_at: string;
            summary: components["schemas"]["CertificateSummary"];
            body_hash: components["schemas"]["Hash"];
            signing_key_id: string;
            verified: boolean;
            /** Format: date-time */
            verified_at: string;
            failure_reason: components["schemas"]["Code"] | null;
            /** Format: date-time */
            received_at: string;
        };
        CertificateDetail: {
            certificate: components["schemas"]["Certificate"];
            /** @description The signed body exactly as received (see registry.yaml CertificateBody). */
            body: Record<string, never>;
            signature: string;
        };
        CertificatePage: {
            items: components["schemas"]["Certificate"][];
            total: number;
            limit: number;
            offset: number;
        };
        AuditEntry: {
            /** Format: uuid */
            audit_id: string;
            seq: number;
            /** Format: date-time */
            at: string;
            /** @enum {string} */
            actor_type: "USER" | "SYSTEM";
            /** Format: uuid */
            actor_user_id: string | null;
            action: components["schemas"]["Code"];
            object_type: components["schemas"]["Code"];
            /** Format: uuid */
            object_id: string | null;
            /** @enum {string} */
            outcome: "SUCCESS" | "DENIED" | "FAILURE";
            request_id: string | null;
            /** @description Codes, counts and identifiers only. Never a raw loan value. */
            detail: Record<string, never>;
            prev_hash: components["schemas"]["Hash"];
            entry_hash: components["schemas"]["Hash"];
        };
        AuditPage: {
            items: components["schemas"]["AuditEntry"][];
            total: number;
            limit: number;
            offset: number;
        };
        LineageRawRow: {
            /** Format: uuid */
            raw_id: string;
            row_number: number;
            /** @description Header to cell text exactly as the lender sent it. */
            raw_payload: {
                [key: string]: string;
            };
            /** @description The cell texts of the record in file order, exactly as parsed (nothing trimmed). */
            raw_cells?: string[];
            /** @description The exact source text of the record, including its line terminator and any blank lines before it. */
            raw_text?: string;
            row_sha256: components["schemas"]["Hash"];
            /** Format: date-time */
            received_at: string;
        };
        LineageCheck: {
            /** Format: uuid */
            check_id: string;
            check_type: components["schemas"]["CheckType"];
            result: components["schemas"]["CheckOutcome"];
            reason_code: components["schemas"]["Code"];
            /** @description What the outside source returned and the rule applied. */
            evidence: Record<string, never>;
            /** Format: date-time */
            checked_at: string;
        };
        LineageToken: {
            token_kind: components["schemas"]["TokenKind"];
            token: components["schemas"]["Hash"];
            key_version: string;
            /** Format: date-time */
            created_at: string;
        };
        LineageRegistryRequest: {
            /** Format: uuid */
            request_id: string;
            kind: components["schemas"]["TapeKind"];
            /** @enum {string} */
            origin: "TAPE" | "RESUBMIT";
            idempotency_key: components["schemas"]["Hash"];
            item_count: number;
            attempts: number;
            /** Format: date-time */
            sent_at: string | null;
            response_status: number | null;
            outcome: components["schemas"]["RegistryItemOutcome"];
        };
        LineageStep: {
            /** Format: uuid */
            submission_id: string;
            kind: components["schemas"]["TapeKind"];
            file_name: string;
            file_sha256: components["schemas"]["Hash"];
            /** Format: date */
            as_of_date: string;
            disposition: components["schemas"]["RowDisposition"];
            raw_row: components["schemas"]["LineageRawRow"];
            cleaning_issues: components["schemas"]["CleaningIssue"][];
            checks: components["schemas"]["LineageCheck"][];
            registry_request: components["schemas"]["LineageRegistryRequest"] | null;
            certificate: components["schemas"]["Certificate"] | null;
        };
        LoanLineage: {
            loan: components["schemas"]["Loan"];
            /** @description One entry per tape the loan appeared on, oldest first. */
            steps: components["schemas"]["LineageStep"][];
            tokens: components["schemas"]["LineageToken"][];
            alerts: components["schemas"]["Alert"][];
            /** @description Audit entries whose object is this loan, its alerts or its submissions, oldest first (at most 200). */
            audit: components["schemas"]["AuditEntry"][];
        };
        CheckpointRef: {
            checkpoint_seq: number;
            last_event_seq: number;
            head_hash: components["schemas"]["Hash"];
            /** Format: date-time */
            verified_at: string;
        };
        CheckpointFailure: {
            /** Format: uuid */
            checkpoint_id: string;
            checkpoint_seq: number;
            /** @enum {string} */
            failure_reason: "BAD_SIGNATURE" | "UNKNOWN_SIGNING_KEY" | "NON_MONOTONIC" | "FORK" | "CHAIN_BREAK" | "HEAD_MISMATCH";
            /** @description The first ledger seq where the chain does not verify, when the reason is CHAIN_BREAK or HEAD_MISMATCH. */
            first_bad_event_seq: number | null;
            /** Format: date-time */
            received_at: string;
        };
        RegistryChainSection: {
            status: components["schemas"]["IntegrityStatus"];
            checkpoints_received: number;
            checkpoints_verified: number;
            last_verified: components["schemas"]["CheckpointRef"] | null;
            failures: components["schemas"]["CheckpointFailure"][];
        };
        CertificateSection: {
            status: components["schemas"]["IntegrityStatus"];
            total: number;
            verified: number;
            failures: {
                /** Format: uuid */
                certificate_id: string;
                /** @enum {string} */
                failure_reason: "BAD_SIGNATURE" | "UNKNOWN_SIGNING_KEY" | "BODY_HASH_MISMATCH" | "CONTENT_MISMATCH" | "CERTIFICATE_MISSING";
            }[];
        };
        AuditChainSection: {
            status: components["schemas"]["IntegrityStatus"];
            entries: number;
            last_seq: number;
            first_bad_seq: number | null;
        };
        RawDataSection: {
            status: components["schemas"]["IntegrityStatus"];
            submissions_checked: number;
            rows_checked: number;
            bad_submission_ids: string[];
        };
        DatabaseControl: {
            name: components["schemas"]["Code"];
            ok: boolean;
        };
        DatabaseControlsSection: {
            status: components["schemas"]["IntegrityStatus"];
            controls: components["schemas"]["DatabaseControl"][];
            /** @description The role violations behind a false control, newest first, at most 200. */
            violations?: {
                control: components["schemas"]["Code"];
                code: components["schemas"]["Code"];
                object: string | null;
            }[];
            violations_total?: number;
        };
        RegistryMessagesSection: {
            status: components["schemas"]["IntegrityStatus"];
            /** @description Registry outbox messages of a known type whose payload did not match the contract. They are kept as evidence and acknowledged. */
            quarantined: number;
            /** @description The quarantined messages, newest first, at most 200. */
            messages?: {
                /** Format: uuid */
                quarantine_id: string;
                /** Format: uuid */
                message_id: string | null;
                message_type: string;
                reason: components["schemas"]["Code"];
                /** Format: date-time */
                received_at: string;
                payload_withheld: boolean;
                open: boolean;
            }[];
            outbox?: {
                /** Format: date-time */
                last_complete_sync_at: string | null;
                blind: boolean;
                /** Format: date-time */
                blind_since: string | null;
                reason: components["schemas"]["Code"] | null;
            };
        };
        IntegrityReport: {
            /**
             * @description BROKEN when any section is BROKEN. NOT_VERIFIED sections do not make the report BROKEN.
             * @enum {string}
             */
            status: "OK" | "BROKEN";
            /** Format: date-time */
            generated_at: string;
            /** Format: date-time */
            last_deep_verification_at: string | null;
            registry_chain: components["schemas"]["RegistryChainSection"];
            certificates: components["schemas"]["CertificateSection"];
            audit_log: components["schemas"]["AuditChainSection"];
            raw_data: components["schemas"]["RawDataSection"];
            database_controls: components["schemas"]["DatabaseControlsSection"];
            registry_messages?: components["schemas"]["RegistryMessagesSection"];
            evidence?: components["schemas"]["EvidenceSection"];
        };
        EvidenceSection: {
            status: components["schemas"]["IntegrityStatus"];
            problems: {
                table: string;
                row_id: string | null;
                /** @enum {string} */
                problem: "ROW_MISSING" | "ROW_UNAUDITED" | "SEQUENCE_GAP" | "DIGEST_MISMATCH" | "DERIVATION_MISMATCH" | "STATE_MISMATCH" | "UNREADABLE";
                stage?: components["schemas"]["TapeStatus"] | null;
            }[];
            problems_total?: number;
        };
        SyncResult: {
            messages_processed: number;
            alerts_created: number;
            case_updates_applied: number;
            checkpoints_verified: number;
            checkpoints_failed: number;
        };
        Health: {
            /** @enum {string} */
            status: "ok";
            /** @enum {string} */
            service: "bank_agent";
            bank_code: string;
        };
        ErrorDetail: {
            /** @description Field name, JSON pointer or identifier name. Never a submitted loan value. */
            field: string;
            /** @description Issue code, or an identifier (UUID) when the error refers to existing objects. */
            issue: string;
        };
        ErrorResponse: {
            error: {
                /** @enum {string} */
                code: "INVALID_CREDENTIALS" | "LOGIN_RATE_LIMITED" | "UNAUTHENTICATED" | "FORBIDDEN" | "VALIDATION_ERROR" | "NOT_FOUND" | "METHOD_NOT_ALLOWED" | "FACILITY_NOT_FOUND" | "TAPE_DUPLICATE" | "TAPE_TOO_LARGE" | "TAPE_NOT_UTF8" | "TAPE_EMPTY" | "TAPE_HEADER_INVALID" | "TAPE_MALFORMED" | "TAPE_NOT_RETRYABLE" | "LOAN_NOT_LOCKED" | "LOAN_NOT_RESUBMITTABLE" | "ALERT_TRANSITION_INVALID" | "POSITION_ALREADY_RECORDED" | "USER_EMAIL_TAKEN" | "LAST_ADMIN" | "REGISTRY_INTEGRITY_BROKEN" | "DEPENDENCY_REJECTED" | "DEPENDENCY_UNAVAILABLE" | "NOT_READY" | "INTERNAL_ERROR";
                /** @description Fixed sentence for the code. Never contains request data. */
                message: string;
                request_id: string;
                details?: components["schemas"]["ErrorDetail"][];
            };
        };
    };
    responses: {
        /** @description Error. See `error.code`. */
        Error: {
            headers: {
                [name: string]: unknown;
            };
            content: {
                "application/json": components["schemas"]["ErrorResponse"];
            };
        };
    };
    parameters: {
        Limit: number;
        Offset: number;
        SubmissionId: string;
        LoanId: string;
        AlertId: string;
    };
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    login: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["LoginRequest"];
            };
        };
        responses: {
            /** @description Authenticated. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LoginResponse"];
                };
            };
            /** @description INVALID_CREDENTIALS. Same response for an unknown email, a wrong password and an inactive user. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            422: components["responses"]["Error"];
            /** @description LOGIN_RATE_LIMITED. Too many failed attempts for this email or client address. */
            429: {
                headers: {
                    "Retry-After"?: number;
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    getCurrentUser: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Current session. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Session"];
                };
            };
            401: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    listFacilities: {
        parameters: {
            query?: {
                limit?: components["parameters"]["Limit"];
                offset?: components["parameters"]["Offset"];
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description A page of facilities ordered by name. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FacilityPage"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    listTapes: {
        parameters: {
            query?: {
                facility_id?: string;
                status?: components["schemas"]["TapeStatus"];
                kind?: components["schemas"]["TapeKind"];
                limit?: components["parameters"]["Limit"];
                offset?: components["parameters"]["Offset"];
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description A page of submissions ordered by uploaded_at descending. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TapeSubmissionPage"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    uploadTape: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["TapeUpload"];
            };
        };
        responses: {
            /** @description Received and stored. Processing continues in the background. */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TapeSubmission"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            /** @description FACILITY_NOT_FOUND. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description TAPE_DUPLICATE. The same file was already uploaded for this facility and kind. `details` carries the existing submission_id. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description TAPE_TOO_LARGE (bytes, rows, columns or cell length). */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description VALIDATION_ERROR, TAPE_NOT_UTF8, TAPE_EMPTY, TAPE_HEADER_INVALID or TAPE_MALFORMED. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    getTape: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                submission_id: components["parameters"]["SubmissionId"];
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The submission. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TapeSubmission"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            404: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    listTapeItems: {
        parameters: {
            query?: {
                disposition?: components["schemas"]["RowDisposition"];
                limit?: components["parameters"]["Limit"];
                offset?: components["parameters"]["Offset"];
            };
            header?: never;
            path: {
                submission_id: components["parameters"]["SubmissionId"];
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description A page of rows ordered by row_number. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TapeItemPage"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            404: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    retryTape: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                submission_id: components["parameters"]["SubmissionId"];
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Queued again at its last completed stage. */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TapeSubmission"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            404: components["responses"]["Error"];
            /** @description TAPE_NOT_RETRYABLE. The submission is not FAILED, or failed for a reason a retry cannot fix. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            422: components["responses"]["Error"];
        };
    };
    createRelease: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReleaseRequest"];
            };
        };
        responses: {
            /** @description Release submission created. */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TapeSubmission"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            404: components["responses"]["Error"];
            /** @description TAPE_DUPLICATE (identical instruction) or LOAN_NOT_LOCKED (details list the loan_ids). */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            422: components["responses"]["Error"];
        };
    };
    listLoans: {
        parameters: {
            query?: {
                facility_id?: string;
                state?: components["schemas"]["LoanState"];
                /** @description Only loans that appeared on this tape. */
                submission_id?: string;
                limit?: components["parameters"]["Limit"];
                offset?: components["parameters"]["Offset"];
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description A page of loans ordered by updated_at descending then loan_id. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LoanPage"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    searchLoans: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["LoanSearchRequest"];
            };
        };
        responses: {
            /** @description Matching loans (at most 50), newest first. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LoanPage"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    getLoan: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                loan_id: components["parameters"]["LoanId"];
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The loan. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Loan"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            404: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    getLoanLineage: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                loan_id: components["parameters"]["LoanId"];
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The lineage. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LoanLineage"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            404: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    resubmitLoan: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                loan_id: components["parameters"]["LoanId"];
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Registry decision applied. The loan is LOCKED or still CONFLICT. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Loan"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            404: components["responses"]["Error"];
            /** @description LOAN_NOT_RESUBMITTABLE. The loan is not in CONFLICT or has an alert that is not CLEARED. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            422: components["responses"]["Error"];
            502: components["responses"]["Error"];
            /** @description DEPENDENCY_UNAVAILABLE. Nothing changed; repeat the call (it is idempotent). */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    listAlerts: {
        parameters: {
            query?: {
                status?: components["schemas"]["AlertStatus"];
                match_kind?: components["schemas"]["MatchKind"];
                loan_id?: string;
                limit?: components["parameters"]["Limit"];
                offset?: components["parameters"]["Offset"];
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description A page of alerts ordered by received_at descending. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlertPage"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    getAlert: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                alert_id: components["parameters"]["AlertId"];
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The alert. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Alert"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            404: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    reviewAlert: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                alert_id: components["parameters"]["AlertId"];
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AlertReviewRequest"];
            };
        };
        responses: {
            /** @description The alert after the action. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Alert"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            404: components["responses"]["Error"];
            /** @description ALERT_TRANSITION_INVALID or POSITION_ALREADY_RECORDED. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            422: components["responses"]["Error"];
            502: components["responses"]["Error"];
            503: components["responses"]["Error"];
        };
    };
    listCertificates: {
        parameters: {
            query?: {
                submission_id?: string;
                verified?: boolean;
                limit?: components["parameters"]["Limit"];
                offset?: components["parameters"]["Offset"];
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description A page of certificates ordered by received_at descending. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CertificatePage"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    getCertificate: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                certificate_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The certificate. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CertificateDetail"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            404: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    getIntegrity: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The integrity report (status BROKEN is still a 200). */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["IntegrityReport"];
                };
            };
            401: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    runDeepVerification: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The fresh report. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["IntegrityReport"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            422: components["responses"]["Error"];
            502: components["responses"]["Error"];
            503: components["responses"]["Error"];
        };
    };
    syncRegistry: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Counts of messages processed. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SyncResult"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            422: components["responses"]["Error"];
            502: components["responses"]["Error"];
            503: components["responses"]["Error"];
        };
    };
    listAuditLog: {
        parameters: {
            query?: {
                after_seq?: number;
                action?: string;
                object_type?: string;
                object_id?: string;
                actor_user_id?: string;
                limit?: components["parameters"]["Limit"];
                offset?: components["parameters"]["Offset"];
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description A page of entries ordered by seq ascending. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuditPage"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    listUsers: {
        parameters: {
            query?: {
                limit?: components["parameters"]["Limit"];
                offset?: components["parameters"]["Offset"];
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description A page of users ordered by email. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserPage"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    createUser: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UserCreate"];
            };
        };
        responses: {
            /** @description Created. */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["User"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            /** @description USER_EMAIL_TAKEN. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            422: components["responses"]["Error"];
        };
    };
    updateUser: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                user_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UserUpdate"];
            };
        };
        responses: {
            /** @description Updated. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["User"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            404: components["responses"]["Error"];
            409: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    liveness: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Process is up. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Health"];
                };
            };
        };
    };
    readiness: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Ready. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Health"];
                };
            };
            503: components["responses"]["Error"];
        };
    };
}
