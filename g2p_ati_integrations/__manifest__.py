{
    "name": "Imported Records Integration",
    "version": "17.0.1.1.0",
    "summary": "Review imported farmer records and turn them into farmer drafts",
    "category": "G2P",
    "description": """
Imported farmer records (g2p.imported.record) are reviewed, assigned to regions and
languages, and turned into farmer drafts that go through the Draft Publish workflow.
Self-contained: farmer data, land/crop/livestock lines and master data (regions,
zones, woredas, kebeles, crops, ...) live in this module.
""",
    "depends": ["g2p_draft_publish"],
    "data": [
        "security/rules.xml",
        "security/ir.model.access.csv",
        "data/validation_status_data.xml",
        "data/import_lookup_data.xml",
        "data/kebele_data.xml",
        "views/configuration_views.xml",
        "views/imported_record_views.xml",
        "views/draft_record_views.xml",
        "views/menus.xml",
    ],
    "author": "OpenG2P",
    "website": "https://openg2p.org",
    "installable": True,
    "application": True,
    "auto_install": False,
    "license": "LGPL-3",
}
