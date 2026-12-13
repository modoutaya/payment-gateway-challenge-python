# Design decisions

Each choice made while building the gateway, with the reason behind it, the alternatives that were set aside, and its consequences.

1. [Lightweight hexagonal architecture](#1-lightweight-hexagonal-architecture)
2. [Docker as the only toolchain](#2-docker-as-the-only-toolchain)
3. [Rejected is a 422, Declined is a 201](#3-rejected-is-a-422-declined-is-a-201)
4. [Validation at two levels](#4-validation-at-two-levels)
5. [Business assumptions](#5-business-assumptions)
6. [No retry, and a 502 means an unconfirmed outcome](#6-no-retry-and-a-502-means-an-unconfirmed-outcome)
7. [The bank is called before the payment is stored](#7-the-bank-is-called-before-the-payment-is-stored)
8. [A malformed payment id gives a 404](#8-a-malformed-payment-id-gives-a-404)
9. [Card data never leaves the request](#9-card-data-never-leaves-the-request)
10. [JSON logs and a generated request id](#10-json-logs-and-a-generated-request-id)
11. [In-memory storage](#11-in-memory-storage)

## 1. Lightweight hexagonal architecture

- **Decision**: the business logic lives in `core/` (the `PaymentService`, the domain types and the two ports `AcquiringBank` and `PaymentRepository`). `api/` is the inbound adapter, `adapters/` holds the outbound ones. `create_app(bank=...)` wires everything by hand: the routes receive the service through a closure.
- **Why**: the core can be tested without HTTP, and the bank or the storage can be replaced without touching it. Wiring by hand keeps every dependency visible.
- **Alternatives**: FastAPI's `Depends` or `app.state`, which hide where the service comes from; a dependency injection framework, too much for two dependencies; a flat layout, where nothing stops the business logic from importing HTTP code.
- **Consequences**: `core/` imports nothing from `api/` or `adapters/`. `create_app` requires the bank, with no default, so a test can never reach the real bank by accident: only `main.py` builds it.

## 2. Docker as the only toolchain

- **Decision**: Python 3.14, Poetry and every tool (pytest, ruff, mypy) run in Docker images. The `Makefile` wraps the commands, and a Dev Container gives VS Code the same environment.
- **Why**: one reproducible environment for development, tests and runtime, with nothing to install on the host but Docker.
- **Alternatives**: a local Python with pyenv and Poetry, which works on one machine and drifts on the next.
- **Consequences**: the runtime image holds only the dependencies and the code, and runs as a non-root user. The HTTP client is `httpx2`, the successor of `httpx`, because Starlette's test client now requires it.

## 3. Rejected is a 422, Declined is a 201

- **Decision**: an invalid request is answered with `422 {"status": "Rejected", "errors": [...]}`, the bank is not called and nothing is stored. A payment the bank refuses is a `201` with `status: Declined`, stored like an authorized one.
- **Why**: Rejected describes the request, not a payment: no payment exists. Declined is a normal outcome of a valid payment, not a client error, so the merchant can retrieve it later.
- **Alternatives**: storing rejected requests as payments, which keeps invalid data and mixes two different things; answering Declined with a 4xx, which would treat the bank's answer as a client mistake.
- **Consequences**: `PaymentStatus` only has `Authorized` and `Declined`. Validation errors and business rule errors (an expired card) share the same `422` body.

## 4. Validation at two levels

- **Decision**: the API schema validates the request (strict integers, no unknown fields, patterns for the card number and the CVV), and the domain objects enforce the same rules in their constructors. Both read the same constants.
- **Why**: the schema gives the merchant precise errors; the domain invariants guarantee that an invalid object can never exist in the core, whatever calls it.
- **Alternatives**: validating only in the API, which leaves the core trusting its callers; validating only in the domain, which gives poorer error messages.
- **Consequences**: digits are checked as ASCII only (`[0-9]`), because Python's `str.isdigit()` also accepts Arabic-Indic or fullwidth digits.

## 5. Business assumptions

- **Decision**: a card is valid until the end of its expiry month, checked against today's date in UTC; the amount is a strictly positive integer in minor units (`1050` is 10.50); the accepted currencies are USD, GBP and EUR.
- **Why**: cards expire at the end of the month they show. UTC makes the check independent of the server's time zone. Integers avoid floating point errors with money. The challenge allows at most three currencies.
- **Alternatives**: accepting a zero amount, which the challenge does not forbid but makes no sense for a payment.
- **Consequences**: the date is injected into the service (`today`), so the expiry tests are deterministic.

## 6. No retry, and a 502 means an unconfirmed outcome

- **Decision**: the bank is called once, with a 5 second timeout. Any non-200 answer, timeout, connection error or unreadable reply gives a `502` whose message says that the outcome could not be confirmed and that the merchant should not retry automatically.
- **Why**: the bank call is not idempotent, so a retry could charge the card twice. After a timeout or an unreadable reply, the bank may have authorized the payment: the gateway must not claim it failed.
- **Alternatives**: retrying with backoff, which needs an idempotency key the simulator does not offer; a `504` for timeouts only, which would give two status codes for the same advice to the merchant.
- **Consequences**: the merchant contacts support with the `X-Request-ID`. Support finds the request in the logs, but the real outcome needs a reconciliation with the bank.

## 7. The bank is called before the payment is stored

- **Decision**: the service asks the bank, then builds and stores the payment. There is no recovery if the storage fails after an authorization, and no idempotency key.
- **Why**: the simulator offers neither an operation lookup nor an idempotency key, so a recovery could not find the real outcome reliably. The in-memory store can only fail on a duplicate id, a UUID4 collision.
- **Alternatives**: a full recovery flow, which would add complexity without a real guarantee here.
- **Consequences**: in production, a payment would be stored as `Pending` before the bank call, with its id generated first and sent to the bank as a stable reference; its status would be updated after the answer, and a reconciliation job would resolve the payments left `Pending`. A database transaction alone cannot make the bank call and the local write atomic. The merchant would send an idempotency key (Checkout's `Cko-Idempotency-Key`) to retry safely.

## 8. A malformed payment id gives a 404

- **Decision**: `GET /payments/{id}` answers `404 {"message": "Payment not found"}` for an unknown id and for an id that is not a UUID.
- **Why**: an id that is not a UUID simply matches no payment. Checkout's own OpenAPI specification documents only `200`, `401`, `403`, `404` and `429` for this route, no `400` or `422`.
- **Alternatives**: typing the parameter as a UUID, which makes FastAPI answer `422 Rejected` for a simple read.
- **Consequences**: the route takes a string and parses it itself.

## 9. Card data never leaves the request

- **Decision**: the full card number and the CVV are never stored, logged or returned. The payment keeps only the last four digits. The `422` body is built from field names and messages only.
- **Why**: PCI DSS. FastAPI's default validation error echoes the value received, which can be the CVV or the card number, or the whole body when a field is missing.
- **Alternatives**: keeping FastAPI's default error body, which leaks card data.
- **Consequences**: the domain request hides both fields from its `repr`. Tests check that the card number and the CVV never appear in responses or logs. The bank's authorization code is stored but not returned: the merchant does not need it. This project follows the direct API model, where the merchant's backend sends the full card details in the request body to the gateway (over HTTPS in production; the local setup uses plain HTTP): that is what makes these guarantees essential. Tokenized collection can reduce the exposure of the merchant's backend, but the gateway still receives the card (see the README's production section).

## 10. JSON logs and a generated request id

- **Decision**: logs are JSON lines written with Python's standard `logging` and a small formatter. Every request gets a new id, returned in `X-Request-ID` and added to every log line through a `ContextVar`. An id sent by the client is ignored.
- **Why**: JSON logs can be filtered and shipped as they are, and the request id ties together every line of one request. Generating the id ourselves keeps it unique and trustworthy, as Stripe and Checkout do with their own request ids.
- **Alternatives**: `structlog` or `python-json-logger`, extra dependencies for a few lines of code; passing the request id down to the service, which would leak an HTTP concern into the core.
- **Consequences**: uvicorn runs with `--no-access-log`, since the app logs each request itself. The header is the common `X-Request-ID`, not Checkout's `Cko-Request-Id`. `GET /health` is a liveness check that does not call the bank.

## 11. In-memory storage

- **Decision**: payments are kept in a dictionary in the process memory.
- **Why**: the challenge allows it, and the `PaymentRepository` port keeps a real database a matter of writing a new adapter.
- **Alternatives**: a database, which the challenge does not require.
- **Consequences**: payments are lost on restart and not shared between processes, so the API must run a single worker (uvicorn's default).
