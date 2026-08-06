# Client Search API (`GET /api/clients/search`)

This endpoint is designed for **fast typeahead / search results** in the UI (e.g., Android search screen). It returns a lightweight list of matches, not a full client profile.

## Authentication

This endpoint is under the `/api/*` namespace and is **not** a public endpoint.

Send a JWT bearer token:

- `Authorization: Bearer <access_token>`

If the token is missing/invalid/expired, the API returns **401**.

## Request

**Method:** `GET`

**Path:** `/api/clients/search`

### Query Parameters

- `q` (string, required)
  - Search string.
  - If missing/blank or shorter than 2 characters, the endpoint returns `[]`.
- `limit` (int, optional)
  - Default: `10`
  - Max: `50` (values above 50 are capped)

### Search Behavior

The search matches (case-insensitive, partial match):

- Clients by:
  - `Client.name`
  - `Client.customer_code`
  - `Client.phone` (legacy)
  - `Client.email` (legacy)
  - `Client.phones` (JSON array)
  - `Client.emails` (JSON array)
- Clients by **policy number**:
  - Joins `Client` → `Policy` and matches `Policy.policy_number`

## Response

**Status:** `200 OK`

**Body:** JSON array of result objects.

Each object contains:

- `customer_code` (string)
- `name` (string)
- `phone` (string or null)
- `city` (string or null)
- `province` (string or null)
- `matching_policy` (string or null)
  - If the query appears to match one of the client’s policy numbers, this will contain the first matching policy number.
  - Otherwise it will be `null`.

### Example

Request:

`GET /api/clients/search?q=4367&limit=5`

Response:

```json
[
  {
    "customer_code": "436718",
    "name": "Kevin Martel",
    "phone": "555-1234",
    "city": "Toronto",
    "province": "ON",
    "matching_policy": null
  }
]
```

## Recommended Android Usage

- Use this endpoint for the **search screen** / autocomplete.
- After the user selects a client, fetch the full profile via:
  - `GET /api/clients/{customer_code}?include=policies,events`

Notes:

- `events` are included _inside_ policies (policy events), not as a top-level client field.
- If Todos are removed in the backend, do **not** request `include=todos`.
