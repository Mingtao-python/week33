# Product A security notes

## Controls tested

- Missing and invalid keys return 401; valid identity is mapped only from server configuration.
- Identity and authorization are separate: each route checks its named scope.
- Tenant IDs come from the key map, never from request bodies. SQL reads, writes, deletes and semantic searches filter by that tenant.
- Input models reject extra fields and apply length, range, category, pagination and top-k bounds.
- Validation and unexpected errors use a uniform response; no exception detail or credential is returned.
- The retrieval audit keeps request metadata only. It never writes the API key, query text or request body.
- Responses expose explicit public fields; the internal vector and owner identity are not serialized.

## Limits

API keys are synthetic and environment configured. There is no TLS, real identity provider, key rotation, rate limit, production secrets manager, or tamper-resistant audit system. The app binds to loopback and uses demo records. Do not enter real student data or expose the service to a network.
