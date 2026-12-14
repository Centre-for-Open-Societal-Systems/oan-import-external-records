from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    # Approvers only see and review records of their regions and languages.
    asigned_region = fields.Many2many(
        "g2p.import.lookup",
        "g2p_res_partner_region_rel",
        "partner_id",
        "lookup_id",
        string="Regions",
        domain=[("category", "=", "region")],
    )
    language_skills = fields.Many2many(
        "g2p.import.lookup",
        "g2p_res_partner_language_rel",
        "partner_id",
        "lookup_id",
        string="Languages",
        domain=[("category", "=", "language")],
    )

    def write(self, vals):
        result = super().write(vals)
        if "asigned_region" in vals or "language_skills" in vals:
            # Record rules read these fields: drop cached rule domains.
            self.env.registry.clear_cache()
        return result
