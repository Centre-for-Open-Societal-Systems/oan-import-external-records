# Part of OpenG2P. See LICENSE file for full copyright and licensing details.
{
    "name": "OpenG2P Draft Publish",
    "summary": "Draft records with a submit / approve / reject workflow",
    "category": "G2P",
    "version": "17.0.2.0.0",
    "sequence": 1,
    "author": "OpenG2P",
    "website": "https://openg2p.org",
    "license": "LGPL-3",
    "depends": ["base", "mail", "web"],
    "data": [
        "security/rules.xml",
        "security/ir.model.access.csv",
        "wizards/rejection.xml",
        "views/draft_records.xml",
    ],
    "installable": True,
    "application": True,
    "auto_install": False,
}
