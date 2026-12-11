# API version and migration guide

## Versions run side by side

V1 and V2 remain available at the same time. A client chooses its version in the URL; changing the FastAPI/OpenAPI metadata does not change the business API by itself.

| Resource value | V1 | V2 | Change |
|---|---|---|---|
| Document identifier | `document_id` | `id` | Breaking rename |
| Full note text | `content` | `snippet` | Breaking rename |
| Category | `category` | `metadata.category` | Breaking nesting change |
| List container | `items` | `data` | Breaking rename |
| Search result list | `matches` | `results` | Breaking rename |
| Search score | `score` | `relevance` | Breaking rename |
| V1 summary | `summary` (optional, nullable) | not included | Additive V1 field; old clients can ignore it |

## Upgrade steps

1. Keep using V1 until the client can parse the V2 names and nested metadata.
2. Update the path prefix and the fields listed above in one client release.
3. Test the API key scopes and tenant behavior against V2 before switching traffic.
4. V1 is not removed by this demo. A real sunset requires a published date, usage evidence and a migration window.

## Compatibility evidence

The automated tests call both versions against the same seeded store and verify their respective public shapes. `test_v1_optional_summary_is_backward_compatible` projects only the old V1 fields to simulate a prior client. `test_get_v2_uses_new_nested_metadata_shape` verifies the explicit breaking rename for V2.
