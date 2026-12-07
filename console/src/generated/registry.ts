// Generated from contracts/registry.yaml by console/scripts/generate-client.mjs.
// Do not edit by hand: change the contract, then run npm run generate.

export interface paths {
    "/v1/submissions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Submit codes to lock (BACK_BOOK, PLEDGE) or release (RELEASE) */
        post: operations["createSubmission"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/submissions/{submission_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Stored result of one of the caller's submissions */
        get: operations["getSubmission"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/outbox": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Unacknowledged messages for the caller, oldest first
         * @description Delivery is at least once. A message is returned on every call until it is acknowledged.
         */
        get: operations["listOutbox"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/outbox/{message_id}/ack": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Acknowledge one message (idempotent) */
        post: operations["ackOutboxMessage"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/cases": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Cases the caller is a party to (own side only) */
        get: operations["listCases"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/cases/{case_id}/resolution": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Record the caller's position on a case
         * @description Each party records one position. When both parties have recorded the
         *     same position the case resolves: DATA_ERROR gives CLEARED_DATA_ERROR,
         *     CONFIRMED_DOUBLE_PLEDGE gives CONFIRMED. Differing positions leave the
         *     case OPEN. Repeating the same position is idempotent (200). The
         *     registry itself resolves a case as CLEARED_LATE_RELEASE when the
         *     holder releases the matched lock. No free text is accepted, so a raw
         *     value cannot reach the registry through this endpoint.
         */
        post: operations["postCasePosition"];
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
        /** Signed certificate for one of the caller's submissions */
        get: operations["getCertificate"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/ledger/events": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Ledger events in sequence order
         * @description `view=headers` (default) returns hash chain headers without payloads
         *     and is open to every member, so any bank can verify that a new
         *     checkpoint extends the last one it stored. `view=full` adds payloads
         *     (codes only) and requires an auditor or operator key (403 FORBIDDEN
         *     otherwise).
         */
        get: operations["listLedgerEvents"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/checkpoints/latest": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The most recent signed checkpoint */
        get: operations["getLatestCheckpoint"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/healthz": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Liveness */
        get: operations["health"];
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
        /** @description OPRF derived code, lower case hex of a SHA-256 digest. */
        Token: string;
        Hash: string;
        /** @description Ed25519 signature, standard base64 with padding (88 characters). */
        Signature: string;
        /** @description `<holder 1 key version>.<holder 2 key version>`, for example `1.1`. */
        KeyVersion: string;
        /** @enum {string} */
        TokenKind: "ASSET" | "VIN" | "BORROWER" | "AMOUNT_EXACT" | "AMOUNT_100" | "AMOUNT_1000" | "DATE_DAY" | "DATE_MONTH";
        /** @enum {string} */
        SubmissionKind: "BACK_BOOK" | "PLEDGE" | "RELEASE";
        /** @enum {string} */
        MatchKind: "EXACT" | "LIKELY";
        /** @enum {string} */
        MatchBasis: "ASSET" | "FIELDS";
        /** @enum {string} */
        CaseStatus: "OPEN" | "CLEARED_DATA_ERROR" | "CLEARED_LATE_RELEASE" | "CONFIRMED";
        FieldTokens: {
            VIN: components["schemas"]["Token"];
            BORROWER: components["schemas"]["Token"];
            AMOUNT_EXACT: components["schemas"]["Token"];
            AMOUNT_100: components["schemas"]["Token"];
            AMOUNT_1000: components["schemas"]["Token"];
            DATE_DAY: components["schemas"]["Token"];
            DATE_MONTH: components["schemas"]["Token"];
        };
        SubmissionItem: {
            /**
             * Format: uuid
             * @description Caller chosen reference, unique inside the request, echoed in the result.
             */
            item_ref: string;
            asset_token: components["schemas"]["Token"];
            /** @description Required for BACK_BOOK and PLEDGE. Must be absent for RELEASE. */
            field_tokens?: components["schemas"]["FieldTokens"];
        };
        SubmissionRequest: {
            /** @constant */
            schema_version: 1;
            kind: components["schemas"]["SubmissionKind"];
            key_version: components["schemas"]["KeyVersion"];
            items: components["schemas"]["SubmissionItem"][];
        };
        ItemResult: {
            /** Format: uuid */
            item_ref: string;
            asset_token: components["schemas"]["Token"];
            /**
             * @description Clients must treat an unknown value as REJECTED (additive evolution).
             * @enum {string}
             */
            result: "LOCKED" | "CONFLICT" | "RELEASED" | "REJECTED";
            /**
             * Format: uuid
             * @description Set for LOCKED and RELEASED.
             */
            lock_id: string | null;
            /** @description True only for LOCKED under Rule A. */
            already_held: boolean;
            match_kind: components["schemas"]["MatchKind"] | null;
            match_basis: components["schemas"]["MatchBasis"] | null;
            /** @description Empty unless result is CONFLICT. */
            kinds_matched: components["schemas"]["TokenKind"][];
            /**
             * Format: uuid
             * @description Set for CONFLICT.
             */
            case_id: string | null;
            /**
             * @description Set for REJECTED.
             * @enum {string|null}
             */
            reason: "NOT_HOLDER" | null;
        };
        SubmissionResult: {
            /** Format: uuid */
            submission_id: string;
            /** Format: uuid */
            member_id: string;
            kind: components["schemas"]["SubmissionKind"];
            key_version: components["schemas"]["KeyVersion"];
            /** @enum {string} */
            status: "COMPLETED";
            /** Format: date-time */
            received_at: string;
            /** @description Last ledger seq written by (or current at) this decision. */
            as_of_seq: number;
            /** Format: uuid */
            certificate_id: string;
            results: components["schemas"]["ItemResult"][];
        };
        AlertMessage: {
            /** Format: uuid */
            message_id: string;
            position: number;
            /** @constant */
            type: "ALERT";
            /** Format: date-time */
            created_at: string;
            payload: {
                /** Format: uuid */
                case_id: string;
                /** @enum {string} */
                role: "HOLDER" | "CLAIMANT";
                /** @description The recipient's own asset token for its own loan. */
                asset_token: components["schemas"]["Token"];
                match_kind: components["schemas"]["MatchKind"];
                match_basis: components["schemas"]["MatchBasis"];
                kinds_matched: components["schemas"]["TokenKind"][];
                opened_seq: number;
            };
        };
        CaseUpdateMessage: {
            /** Format: uuid */
            message_id: string;
            position: number;
            /** @constant */
            type: "CASE_UPDATE";
            /** Format: date-time */
            created_at: string;
            payload: {
                /** Format: uuid */
                case_id: string;
                asset_token: components["schemas"]["Token"];
                status: components["schemas"]["CaseStatus"];
                resolved_seq: number | null;
            };
        };
        CheckpointMessage: {
            /** Format: uuid */
            message_id: string;
            position: number;
            /** @constant */
            type: "CHECKPOINT";
            /** Format: date-time */
            created_at: string;
            payload: components["schemas"]["SignedCheckpoint"];
        };
        OutboxPage: {
            messages: (components["schemas"]["AlertMessage"] | components["schemas"]["CaseUpdateMessage"] | components["schemas"]["CheckpointMessage"])[];
            has_more: boolean;
        };
        CasePositionRequest: {
            /** @enum {string} */
            position: "DATA_ERROR" | "CONFIRMED_DOUBLE_PLEDGE";
        };
        CaseView: {
            /** Format: uuid */
            case_id: string;
            /** @enum {string} */
            role: "HOLDER" | "CLAIMANT";
            asset_token: components["schemas"]["Token"];
            match_kind: components["schemas"]["MatchKind"];
            match_basis: components["schemas"]["MatchBasis"];
            kinds_matched: components["schemas"]["TokenKind"][];
            status: components["schemas"]["CaseStatus"];
            /** @enum {string|null} */
            your_position: "DATA_ERROR" | "CONFIRMED_DOUBLE_PLEDGE" | null;
            /** @description True while the case is OPEN and the other party has not recorded a position. Reveals nothing else about the other party. */
            awaiting_counterparty: boolean;
            opened_seq: number;
            resolved_seq: number | null;
        };
        CasePage: {
            items: components["schemas"]["CaseView"][];
            total: number;
            limit: number;
            offset: number;
        };
        CertificateItem: {
            asset_token: components["schemas"]["Token"];
            /**
             * @description HELD is the certificate word for a CONFLICT result.
             * @enum {string}
             */
            status: "LOCKED" | "HELD" | "RELEASED" | "REJECTED";
        };
        CertificateBody: {
            /** @constant */
            schema_version: 1;
            /** Format: uuid */
            certificate_id: string;
            /** Format: uuid */
            member_id: string;
            /** Format: uuid */
            submission_id: string;
            kind: components["schemas"]["SubmissionKind"];
            key_version: components["schemas"]["KeyVersion"];
            as_of_seq: number;
            /** Format: date-time */
            issued_at: string;
            summary: {
                checked: number;
                locked: number;
                held: number;
                released: number;
                rejected: number;
            };
            /** @description Same order as the submission request. */
            items: components["schemas"]["CertificateItem"][];
        };
        SignedCertificate: {
            body: components["schemas"]["CertificateBody"];
            body_hash: components["schemas"]["Hash"];
            signature: components["schemas"]["Signature"];
            signing_key_id: string;
        };
        CheckpointBody: {
            /** @constant */
            schema_version: 1;
            /** @description Starts at 1, increases by exactly 1. */
            checkpoint_seq: number;
            last_event_seq: number;
            head_hash: components["schemas"]["Hash"];
            /** Format: date-time */
            signed_at: string;
        };
        SignedCheckpoint: {
            body: components["schemas"]["CheckpointBody"];
            signature: components["schemas"]["Signature"];
            signing_key_id: string;
        };
        LedgerEvent: {
            seq: number;
            /** @enum {string} */
            event_type: "MEMBER_JOINED" | "LOCK_ACQUIRED" | "LOCK_RELEASED" | "CONFLICT_DETECTED" | "CASE_OPENED" | "CASE_RESOLVED" | "CERTIFICATE_ISSUED" | "CHECKPOINT_SIGNED" | "KEY_ROTATED";
            payload_hash: components["schemas"]["Hash"];
            prev_hash: components["schemas"]["Hash"];
            event_hash: components["schemas"]["Hash"];
            /** Format: date-time */
            recorded_at: string;
            /** @constant */
            schema_version: 1;
            /** @description Present only with view=full. Codes and registry identifiers only. */
            payload?: Record<string, never>;
        };
        LedgerEventPage: {
            events: components["schemas"]["LedgerEvent"][];
            /** @description Highest seq in the ledger at the time of the call. */
            head_seq: number;
        };
        Health: {
            /** @enum {string} */
            status: "ok";
            /** @enum {string} */
            service: "registry";
            /** @description Present and true on the layer 1 contract test double. */
            test_double?: boolean;
        };
        ErrorDetail: {
            field: string;
            issue: string;
        };
        ErrorResponse: {
            error: {
                /** @enum {string} */
                code: "UNAUTHENTICATED" | "FORBIDDEN" | "VALIDATION_ERROR" | "NOT_FOUND" | "METHOD_NOT_ALLOWED" | "IDEMPOTENCY_KEY_REUSED" | "KEY_VERSION_MISMATCH" | "SUBMISSION_NOT_FOUND" | "CERTIFICATE_NOT_FOUND" | "CASE_NOT_FOUND" | "CASE_ALREADY_RESOLVED" | "POSITION_ALREADY_RECORDED" | "OUTBOX_MESSAGE_NOT_FOUND" | "NO_CHECKPOINT" | "PAYLOAD_TOO_LARGE" | "RATE_LIMITED" | "SERVICE_UNAVAILABLE" | "INTERNAL_ERROR";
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
        RequestId: string;
        Limit: number;
        Offset: number;
    };
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    createSubmission: {
        parameters: {
            query?: never;
            header: {
                "Idempotency-Key": string;
                "X-Request-ID"?: components["parameters"]["RequestId"];
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SubmissionRequest"];
            };
        };
        responses: {
            /** @description Idempotent replay of a stored response. */
            200: {
                headers: {
                    "Idempotent-Replay"?: "true";
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SubmissionResult"];
                };
            };
            /** @description Decided and committed. */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SubmissionResult"];
                };
            };
            401: components["responses"]["Error"];
            /** @description IDEMPOTENCY_KEY_REUSED or KEY_VERSION_MISMATCH. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            413: components["responses"]["Error"];
            /** @description VALIDATION_ERROR. Includes a duplicate asset_token inside one request (issue DUPLICATE_ASSET_TOKEN) and field_tokens present on a RELEASE or missing on a lock request. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description RATE_LIMITED. Daily item cap for this member is exhausted. */
            429: {
                headers: {
                    "Retry-After"?: number;
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            503: components["responses"]["Error"];
        };
    };
    getSubmission: {
        parameters: {
            query?: never;
            header?: {
                "X-Request-ID"?: components["parameters"]["RequestId"];
            };
            path: {
                submission_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The stored result. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SubmissionResult"];
                };
            };
            401: components["responses"]["Error"];
            404: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    listOutbox: {
        parameters: {
            query?: {
                limit?: number;
            };
            header?: {
                "X-Request-ID"?: components["parameters"]["RequestId"];
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Messages ordered by position ascending. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OutboxPage"];
                };
            };
            401: components["responses"]["Error"];
            422: components["responses"]["Error"];
            503: components["responses"]["Error"];
        };
    };
    ackOutboxMessage: {
        parameters: {
            query?: never;
            header?: {
                "X-Request-ID"?: components["parameters"]["RequestId"];
            };
            path: {
                message_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Acknowledged (also returned when it was already acknowledged). */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            401: components["responses"]["Error"];
            404: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    listCases: {
        parameters: {
            query?: {
                status?: components["schemas"]["CaseStatus"];
                limit?: components["parameters"]["Limit"];
                offset?: components["parameters"]["Offset"];
            };
            header?: {
                "X-Request-ID"?: components["parameters"]["RequestId"];
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description A page of cases ordered by opened_seq ascending. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CasePage"];
                };
            };
            401: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    postCasePosition: {
        parameters: {
            query?: never;
            header?: {
                "X-Request-ID"?: components["parameters"]["RequestId"];
            };
            path: {
                case_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CasePositionRequest"];
            };
        };
        responses: {
            /** @description The case as the caller sees it after recording the position. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CaseView"];
                };
            };
            401: components["responses"]["Error"];
            404: components["responses"]["Error"];
            /** @description CASE_ALREADY_RESOLVED, or POSITION_ALREADY_RECORDED when the caller tries to change its position. */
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
    getCertificate: {
        parameters: {
            query?: never;
            header?: {
                "X-Request-ID"?: components["parameters"]["RequestId"];
            };
            path: {
                certificate_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The signed certificate. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SignedCertificate"];
                };
            };
            401: components["responses"]["Error"];
            404: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    listLedgerEvents: {
        parameters: {
            query?: {
                after_seq?: number;
                limit?: number;
                view?: "headers" | "full";
            };
            header?: {
                "X-Request-ID"?: components["parameters"]["RequestId"];
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Events with seq greater than after_seq, ascending, at most limit. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LedgerEventPage"];
                };
            };
            401: components["responses"]["Error"];
            403: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    getLatestCheckpoint: {
        parameters: {
            query?: never;
            header?: {
                "X-Request-ID"?: components["parameters"]["RequestId"];
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The latest signed checkpoint. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SignedCheckpoint"];
                };
            };
            401: components["responses"]["Error"];
            404: components["responses"]["Error"];
            422: components["responses"]["Error"];
        };
    };
    health: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Service is up. */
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
}
