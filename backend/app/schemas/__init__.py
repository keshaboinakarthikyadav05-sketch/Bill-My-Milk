from marshmallow import Schema, ValidationError


def validate_payload(schema_cls: type[Schema], payload: dict | None):
    if payload is None or not isinstance(payload, dict):
        raise ValidationError({"_schema": ["Request body must be a valid JSON object."]})
    return schema_cls().load(payload)
