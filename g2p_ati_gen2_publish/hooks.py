PARAM_PREFIX = "g2p_ati_gen2_publish."

# Sending stays off until the Partner API URL is set in Settings.
DEFAULTS = {
    "enabled": "False",
    "send_on": "publish",
    "payload_format": "farmer_registry",
    "data_model": "DCI",
    "sender_id": "ati-odoo",
    "receiver_id": "ati-registry",
    "signature": "unsigned",
    "timeout": "30",
    "intake_sender_id": "ati-imported-records-partner",
}


def post_init_hook(env):
    params = env["ir.config_parameter"].sudo()
    for key, value in DEFAULTS.items():
        if not params.get_param(PARAM_PREFIX + key):
            params.set_param(PARAM_PREFIX + key, value)
