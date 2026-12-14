{
    "name": "ATI Gen2 Publish",
    "version": "17.0.1.2.0",
    "summary": "Send farmer drafts to the OpenG2P Registry (Gen2) Partner API",
    "category": "G2P",
    "description": """
When a farmer draft from Imported Records is published (or, if configured, submitted),
it is mapped to a DCI farmer record (identity, location, household, membership, farm
inputs, finance, lands, crops, livestock) and POSTed to the Registry Partner API
(/partner/ingest_data?data_model=DCI). With the "Farmer Registry intake" payload format,
each farmer is sent as a signed IMPORTED_RECORDS_TO_FARMER_INTAKE message and becomes a new
"Farmer registration" intake in the registry. Every delivery is logged and failed ones
are retried by a scheduled action.
""",
    "depends": ["g2p_ati_integrations"],
    "external_dependencies": {"python": ["requests", "cryptography"]},
    "data": [
        "security/ir.model.access.csv",
        "data/ir_cron.xml",
        "views/gen2_publish_log_views.xml",
        "views/res_config_settings_views.xml",
        "views/menus.xml",
    ],
    "post_init_hook": "post_init_hook",
    "author": "OpenG2P",
    "website": "https://openg2p.org",
    "installable": True,
    "application": False,
    "auto_install": False,
    "license": "LGPL-3",
}
