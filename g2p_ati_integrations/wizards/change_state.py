from odoo import api, fields, models


class G2PChangeStateWizard(models.TransientModel):
    _name = "change.state.wizard"
    _description = "Change Enrichment Status"

    draft_record_ids = fields.Many2many("draft.record", string="Records")
    validation_status = fields.Many2one("g2p.validation.status", string="Enrichment Status", required=True)
    remark = fields.Char(string="Status Remark")

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        context = self.env.context
        if "draft_record_ids" in fields_list and context.get("active_model") == "draft.record":
            res["draft_record_ids"] = [(6, 0, context.get("active_ids") or [])]
        return res

    def change_kanban_state(self):
        self.ensure_one()
        self.draft_record_ids.write({"validation_status": self.validation_status.id, "status_remark": self.remark})
        return {"type": "ir.actions.act_window_close"}
