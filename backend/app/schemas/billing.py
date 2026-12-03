from marshmallow import Schema, fields, validate


class GenerateBillSchema(Schema):
    customer_id = fields.UUID(required=True)
    year = fields.Integer(required=True, validate=validate.Range(min=2020, max=2100))
    month = fields.Integer(required=True, validate=validate.Range(min=1, max=12))
    finalize = fields.Boolean(load_default=False)
    notes = fields.String(required=False, allow_none=True, validate=validate.Length(max=1000))


class BulkGenerateBillSchema(Schema):
    year = fields.Integer(required=True, validate=validate.Range(min=2020, max=2100))
    month = fields.Integer(required=True, validate=validate.Range(min=1, max=12))
    finalize = fields.Boolean(load_default=False)
    customer_ids = fields.List(fields.UUID(), required=False, allow_none=True)


class BillAdjustmentSchema(Schema):
    amount = fields.Decimal(required=True, as_string=True, places=2)
    reason = fields.String(required=True, validate=validate.Length(min=5, max=1000))


class BillReviseSchema(Schema):
    reason = fields.String(required=True, validate=validate.Length(min=5, max=1000))
    finalize = fields.Boolean(load_default=True)
    notes = fields.String(required=False, allow_none=True, validate=validate.Length(max=1000))


class PaymentCreateSchema(Schema):
    customer_id = fields.UUID(required=True)
    bill_id = fields.UUID(required=False, allow_none=True)
    amount = fields.Decimal(
        required=True, as_string=True, places=2, validate=validate.Range(min=0.01)
    )
    payment_date = fields.Date(required=True)
    payment_method = fields.String(
        required=True, validate=validate.OneOf(["cash", "upi", "bank_transfer", "other"])
    )
    reference_id = fields.String(
        required=False, allow_none=True, validate=validate.Length(max=100)
    )
    notes = fields.String(required=False, allow_none=True, validate=validate.Length(max=1000))


class PaymentVoidSchema(Schema):
    reason = fields.String(required=True, validate=validate.Length(min=5, max=1000))


class BusinessSettingUpdateSchema(Schema):
    dairy_name = fields.String(validate=validate.Length(min=2, max=160))
    tagline = fields.String(validate=validate.Length(min=2, max=200))
    phone = fields.String(allow_none=True, validate=validate.Length(max=32))
    email = fields.String(allow_none=True, validate=validate.Length(max=120))
    address = fields.String(allow_none=True, validate=validate.Length(max=1000))
    gst_number = fields.String(allow_none=True, validate=validate.Length(max=40))
    upi_id = fields.String(allow_none=True, validate=validate.Length(max=120))
    upi_payee_name = fields.String(allow_none=True, validate=validate.Length(max=120))
    bank_details = fields.String(allow_none=True, validate=validate.Length(max=1000))
    payment_instructions = fields.String(allow_none=True, validate=validate.Length(max=1000))
    invoice_prefix = fields.String(validate=validate.Length(min=1, max=20))
    default_due_days = fields.Integer(validate=validate.Range(min=1, max=60))
    whatsapp_default_template = fields.String(validate=validate.Length(min=1, max=120))


class WhatsAppShareSchema(Schema):
    bill_id = fields.UUID(required=True)
    custom_message = fields.String(
        required=False, allow_none=True, validate=validate.Length(max=1000)
    )
    force_resend = fields.Boolean(load_default=False)


class WhatsAppBulkShareSchema(Schema):
    bill_ids = fields.List(
        fields.UUID(), required=True, validate=validate.Length(min=1, max=200)
    )
    custom_message = fields.String(
        required=False, allow_none=True, validate=validate.Length(max=1000)
    )
    force_resend = fields.Boolean(load_default=False)
