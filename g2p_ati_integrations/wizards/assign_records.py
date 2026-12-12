from odoo import api, fields, models


class G2PAssignRecordsWizard(models.TransientModel):
    _name = "assign.records.wizard"
    _description = "Assign Imported Records"

    imported_record_ids = fields.Many2many("g2p.imported.record", string="Records")
    assigned_region = fields.Many2many(
        "g2p.import.lookup",
        "assign_records_wizard_region_rel",
        "wizard_id",
        "lookup_id",
        string="Regions",
        domain=[("category", "=", "region")],
    )
    language_skills = fields.Many2many(
        "g2p.import.lookup",
        "assign_records_wizard_language_rel",
        "wizard_id",
        "lookup_id",
        string="Languages",
        domain=[("category", "=", "language")],
    )

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        context = self.env.context
        if "imported_record_ids" in fields_list and context.get("active_model") == "g2p.imported.record":
            res["imported_record_ids"] = [(6, 0, context.get("active_ids") or [])]
        return res

    def assign_groups(self):
        self.ensure_one()
        update_vals = {}
        if self.assigned_region:
            update_vals["assigned_region"] = [(6, 0, self.assigned_region.ids)]
        if self.language_skills:
            update_vals["assigned_languages"] = [(6, 0, self.language_skills.ids)]
        if self.imported_record_ids and update_vals:
            self.imported_record_ids.write(update_vals)
        return {"type": "ir.actions.act_window_close"}
