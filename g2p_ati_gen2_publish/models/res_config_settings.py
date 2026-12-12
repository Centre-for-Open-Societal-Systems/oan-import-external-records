from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    gen2_publish_enabled = fields.Boolean(
        string="Send farmers to the Registry", config_parameter="g2p_ati_gen2_publish.enabled"
    )
    gen2_send_on = fields.Selection(
        [("publish", "When a draft is published (approved)"), ("submit", "When a draft is submitted")],
        string="Send when",
        default="publish",
        config_parameter="g2p_ati_gen2_publish.send_on",
    )
    gen2_payload_format = fields.Selection(
        [("farmer_registry", "Farmer Registry"), ("ati_gen2", "ATI Gen2 registry")],
        string="Payload format",
        default="farmer_registry",
        config_parameter="g2p_ati_gen2_publish.payload_format",
        help="Farmer Registry: fields named after farmer-registry. "
        "ATI Gen2 registry: the additional_attributes payload read by ati-extension.",
    )
    gen2_partner_api_url = fields.Char(
        string="Partner API URL",
        config_parameter="g2p_ati_gen2_publish.partner_api_url",
        help="Base URL of the OpenG2P Registry Partner API, e.g. http://partner-api:8000",
    )
    gen2_data_model = fields.Char(
        string="Data model", config_parameter="g2p_ati_gen2_publish.data_model", default="DCI"
    )
    gen2_sender_id = fields.Char(
        string="Sender ID",
        config_parameter="g2p_ati_gen2_publish.sender_id",
        help="DCI header.sender_id; the registry maps it to partner PARTNER_<SENDER_ID>",
    )
    gen2_receiver_id = fields.Char(string="Receiver ID", config_parameter="g2p_ati_gen2_publish.receiver_id")
    gen2_signature = fields.Char(string="Signature", config_parameter="g2p_ati_gen2_publish.signature")
    gen2_timeout = fields.Integer(
        string="Timeout (seconds)", config_parameter="g2p_ati_gen2_publish.timeout", default=30
    )
