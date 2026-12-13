# Payment Gateway

A payment gateway that lets a merchant process a card payment through an acquiring bank and retrieve it later. Built with Python 3.14 and FastAPI for the Checkout.com Payment Gateway challenge.

- `POST /payments` validates the payment and sends it to the bank. The result is **Authorized** or **Declined**. An invalid request is **Rejected**: the bank is not called.
- `GET /payments/{id}` returns a payment processed earlier, with only the last four digits of the card.

## Running it

Docker is the only requirement: Python, Poetry and every tool run in containers.

| Command | What it does |
|---|---|
| `make up` | builds and starts the API on http://localhost:8000 and the bank simulator on :8080 |
| `make down` | stops everything |
| `make logs` | follows the API logs (JSON, one line per event) |
| `make test` | runs the unit and API tests (no simulator needed) |
| `make test-integration` | starts the bank simulator and runs the end-to-end tests against it |
| `make lint` | ruff (lint and formatting) and mypy in strict mode; changes nothing |
| `make format` | applies ruff fixes and formatting |
| `make lock` | regenerates `poetry.lock` after a dependency change |

The interactive API documentation is at http://localhost:8000/docs once the API is up.

```bash
make up
curl -X POST localhost:8000/payments -H 'Content-Type: application/json' -d '{
  "card_number": "2222405343248877",
  "expiry_month": 4,
  "expiry_year": 2030,
  "currency": "GBP",
  "amount": 1050,
  "cvv": "123"
}'
```

The bank simulator decides from the **last digit of the card number**: odd gives Authorized, even gives Declined, and 0 makes the bank fail (the gateway then answers 502).

Configuration comes from environment variables, set in `docker-compose.yml`:

| Variable | Default | Meaning |
|---|---|---|
| `BANK_BASE_URL` | none, required | the bank's base URL; the API refuses to start without it |
| `BANK_TIMEOUT_SECONDS` | `5` | the timeout of each call to the bank |

The repository also has a VS Code Dev Container (`.devcontainer/`), so the editor uses the interpreter and the tools of the `test` image.

## API

Two routes. The full request and response schemas, with examples, are in the interactive documentation at http://localhost:8000/docs.

| Route | Status | Meaning |
|---|---|---|
| `POST /payments` | `201` | the bank answered: the payment is `Authorized` or `Declined` (an explicit refusal), stored and returned |
| `POST /payments` | `422` | the request is invalid or the card has expired: `{"status": "Rejected", "errors": [{"field", "message"}]}`; the bank is not called and no payment is created |
| `POST /payments` | `502` | the outcome could not be confirmed: the bank may have authorized the payment, so the merchant must not retry automatically |
| `GET /payments/{id}` | `200` | the payment, as returned when it was created |
| `GET /payments/{id}` | `404` | no payment has this id, or the id is not a UUID |

A payment, with only the last four digits of the card:

```json
{
  "id": "440385ba-03b5-48ee-9e84-53188b204b94",
  "status": "Authorized",
  "last_four_card_digits": "8877",
  "expiry_month": 4,
  "expiry_year": 2030,
  "currency": "GBP",
  "amount": 1050
}
```

Every response carries an `X-Request-ID` header. The same id is on every log line written while serving the request, so a merchant can quote it to support.

## Design

A hexagonal architecture, kept small and without a dependency injection framework.

![Architecture: the HTTP API calls the core, the core calls two ports, adapters implement the ports](docs/architecture.svg)

- **The core** (`core/`: `service.py` and `domain/`) holds the business logic. It knows nothing about HTTP, the bank's format or the storage, and imports nothing from `api/` or `adapters/`.
- **The ports** are the two interfaces the core needs, in `core/ports.py`. The core calls them without knowing which implementation is behind.
- **The adapters** connect the core to the outside world: `api/` receives the merchant's requests, `adapters/` implements the ports for the bank and the storage.
- **`main.py`** builds the real `SimulatorBankClient` and passes it to `create_app` (`app.py`), which wires everything. Tests pass a fake bank instead.

How a `POST /payments` flows, and where each outcome comes from:

```mermaid
sequenceDiagram
    participant M as Merchant
    participant A as API (routes)
    participant S as PaymentService
    participant B as SimulatorBankClient
    participant Bank as Bank simulator
    participant R as Repository

    M->>A: POST /payments
    Note over A: invalid body: 422 Rejected
    A->>S: process(AuthorizationRequest)
    Note over S: card expired: 422 Rejected
    S->>B: authorize(request)
    B->>Bank: POST /payments (expiry_date MM/YYYY)
    Bank-->>B: authorized, declined or 503
    Note over B: error, timeout or bad reply: 502
    B-->>S: AuthorizationResult
    S->>R: save(Payment), last four digits only
    S-->>A: Payment
    A-->>M: 201 Authorized or Declined
```

Every error is turned into its HTTP response in one place, `api/errors.py`.

**Why this split:** a real database or another acquiring bank is a new adapter implementing the same port, with no change to the core or the API. And each part is tested alone: the core with a fake bank and repository, the bank client with a mocked HTTP transport, the API with a fake bank.

## Decisions and assumptions

The short version; [docs/decisions.md](docs/decisions.md) explains each one, with the alternatives set aside.

1. [Lightweight hexagonal architecture](docs/decisions.md#1-lightweight-hexagonal-architecture): the core knows nothing about HTTP, the bank or the storage.
2. [Docker as the only toolchain](docs/decisions.md#2-docker-as-the-only-toolchain).
3. [Rejected is a 422, Declined is a 201](docs/decisions.md#3-rejected-is-a-422-declined-is-a-201): a rejected request creates no payment; a declined payment is stored.
4. [Validation at two levels](docs/decisions.md#4-validation-at-two-levels): the API schema and the domain invariants, from the same constants.
5. [Business assumptions](docs/decisions.md#5-business-assumptions): a card is valid until the end of its expiry month (UTC), the amount is strictly positive, three currencies.
6. [No retry, and a 502 means an unconfirmed outcome](docs/decisions.md#6-no-retry-and-a-502-means-an-unconfirmed-outcome): the bank may have authorized the payment.
7. [The bank is called before the payment is stored](docs/decisions.md#7-the-bank-is-called-before-the-payment-is-stored): no recovery and no idempotency here, and what production would do.
8. [A malformed payment id gives a 404](docs/decisions.md#8-a-malformed-payment-id-gives-a-404), as in Checkout's API.
9. [Card data never leaves the request](docs/decisions.md#9-card-data-never-leaves-the-request): never stored, logged or returned.
10. [JSON logs and a generated request id](docs/decisions.md#10-json-logs-and-a-generated-request-id).
11. [In-memory storage](docs/decisions.md#11-in-memory-storage): a single worker.

## Testing

- **Unit tests** cover the domain rules and their edge cases, the service with a fake bank and repository, and the bank client with a mocked HTTP transport (authorized, declined, error status, timeout, unreadable reply).
- **API tests** call the app in-process (`TestClient`) with a fake bank: status codes, response bodies, validation, error formats, and the absence of card data in responses and logs.
- **Integration tests** run the whole app with the real bank client against the simulator, one card per outcome (Authorized, Declined, bank failure).

`make test` runs the first two groups; `make test-integration` runs the last one.

## What production would need

- **Idempotency and recovery**: an idempotency key on `POST /payments` (as Checkout's `Cko-Idempotency-Key`), so that a merchant can safely retry after a timeout; payments stored as `Pending` before the bank call, and a reconciliation with the bank for unknown outcomes (see [decision 7](docs/decisions.md#7-the-bank-is-called-before-the-payment-is-stored)).
- **Persistent storage** (a database) instead of memory, which also allows several instances.
- **Merchant authentication** (API keys), and each merchant only sees its own payments.
- **The `request_id` in error bodies**, as Checkout does, so the merchant can quote it even without reading the headers.
- **Metrics and tracing** (OpenTelemetry), alerts on the bank error rate and latency, and a readiness check.
- **PCI DSS scope**. This project follows the direct API model: the merchant's backend sends the full card details in the body of `POST /payments` (over HTTPS in production; the local setup uses plain HTTP), so both the merchant's backend and the gateway handle card data and fall within PCI DSS. The exact scope depends on the integration, the systems involved and the assessment that applies. In production:
  - **tokenized collection on the merchant side**: card fields hosted by the gateway send the card straight from the browser to the gateway, which returns a token, and the merchant's backend only sends that token. This can reduce the exposure and the PCI DSS scope of the merchant's backend, but does not necessarily remove it, and the gateway still receives the card;
  - **protection inside the gateway**: only a small isolated service (a card vault) handles the card number, encrypts it and replaces it with a token, so the rest of the gateway only sees tokens. The CVV is never kept after the authorization. TLS everywhere, and restricted access to the vault.
- **Rate limiting**, and a circuit breaker on the bank client so that a failing bank does not exhaust the gateway.
