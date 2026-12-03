from marshmallow import Schema, fields, validate


class LoginSchema(Schema):
    username = fields.String(required=True, validate=validate.Length(min=1, max=160))
    password = fields.String(required=True, validate=validate.Length(min=1, max=128))
    portal = fields.String(
        required=False,
        allow_none=True,
        validate=validate.OneOf(["standard", "manager"]),
    )


class ChangePasswordSchema(Schema):
    current_password = fields.String(
        required=True, validate=validate.Length(min=1, max=128)
    )
    new_password = fields.String(
        required=True, validate=validate.Length(min=8, max=128)
    )


class AdminResetPasswordSchema(Schema):
    new_password = fields.String(
        required=False, allow_none=True, validate=validate.Length(min=8, max=128)
    )
    require_change_on_login = fields.Boolean(load_default=True)


class AdminSetupSchema(Schema):
    display_name = fields.String(required=True, validate=validate.Length(min=2, max=120))
    username = fields.String(required=True, validate=validate.Length(min=3, max=80))
    email = fields.Email(required=False, allow_none=True, load_default=None)
    password = fields.String(required=True, validate=validate.Length(min=8, max=128))
    setup_token = fields.String(required=True, validate=validate.Length(min=8, max=256))


class AdminCreateAccountSchema(Schema):
    display_name = fields.String(required=True, validate=validate.Length(min=2, max=120))
    username = fields.String(required=True, validate=validate.Length(min=3, max=80))
    email = fields.Email(required=False, allow_none=True, load_default=None)
    password = fields.String(required=True, validate=validate.Length(min=8, max=128))
    require_change_on_login = fields.Boolean(load_default=False)
