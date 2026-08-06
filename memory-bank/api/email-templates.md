# Email Templates API

Base path: `/api/email-templates`

## GET /api/email-templates

Returns:

```json
{ "data": [/* templates */] }
```

## GET /api/email-templates/{key}

Returns a single template or **404**.

## POST /api/email-templates

Required:

- `key`
- `name`

Optional:

- `subject`
- `body`

## PUT /api/email-templates/{key}

Updates `name`, `subject`, `body`.

## DELETE /api/email-templates/{key}

- Only non-system templates can be deleted.
- Returns **403** if `is_system` is true.

## POST /api/email-templates/{key}/reset

- Only system templates can be reset.

Source: [app/api/email_template.py](../../app/api/email_template.py).
