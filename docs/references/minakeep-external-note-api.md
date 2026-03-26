# Minakeep External Note API

Source: `https://github.com/stevennana/minakeep` README, "External note API" section.

## Endpoint

- `POST /api/open/notes`
- authentication header: `X-API-Key: <API_KEY>`
- server-to-server only; no CORS support in this wave

## Request body

```json
{
  "title": "Example note",
  "markdown": "# Heading\n\nBody text",
  "isPublished": true
}
```

Rules:

- `title` must be a string
- `markdown` must be a string
- `isPublished` is optional and must be a boolean when present
- unsupported fields are rejected
- omitted `isPublished` leaves the created note private

## Responses

- `201` created
- `400` invalid JSON or unsupported/invalid fields
- `401` missing or invalid `X-API-Key`
- `503` API disabled because `API_KEY` is unset or the owner account is unavailable

Success payload fields used by `mina-github-trend`:

- `note.id`
- `note.title`
- `note.slug`
- `note.isPublished`
- `ownerUrl`
- `publicUrl`

## Operator contract

- the publisher must read `SITE_URL` and `API_KEY` from the configuration layer, not tracked files
- the request body must stay limited to `title`, `markdown`, and optional `isPublished`
- real runs create private notes by default in v1
- dry-runs skip this endpoint entirely and keep the generated artifact locally
