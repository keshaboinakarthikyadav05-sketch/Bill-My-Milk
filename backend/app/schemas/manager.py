from marshmallow import Schema, ValidationError, fields, validate, validates_schema


class ManagerCreateAdminSchema(Schema):
    full_name = fields.String(required=True, validate=validate.Length(min=2, max=120))
    email = fields.Email(required=True, validate=validate.Length(max=160))
    username = fields.String(required=True, validate=validate.Length(min=3, max=80))
    mobile_number = fields.String(required=True, validate=validate.Length(min=10, max=20))
    password = fields.String(required=True, validate=validate.Length(min=8, max=128))
    confirm_password = fields.String(required=True, validate=validate.Length(min=8, max=128))
    is_active = fields.Boolean(load_default=True)
    require_change_on_login = fields.Boolean(load_default=True)

    @validates_schema
    def validate_passwords_match(self, data, **kwargs):
        if data.get("password") != data.get("confirm_password"):
            raise ValidationError(
                {"confirm_password": ["Password and confirmation password must match."]}
            )


class ManagerResetAdminPasswordSchema(Schema):
    new_password = fields.String(
        required=False, allow_none=True, validate=validate.Length(min=8, max=128)
    )
    require_change_on_login = fields.Boolean(load_default=True)


class ManagerRecoveryRequestSchema(Schema):
    identifier = fields.String(required=True, validate=validate.Length(min=3, max=160))
