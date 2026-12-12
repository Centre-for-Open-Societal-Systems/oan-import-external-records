from odoo import api, fields, models


class RejectWizard(models.TransientModel):
    _name = "reject.wizard"
    _description = "Reject Wizard"

    draft_record_ids = fields.Many2many("draft.record", string="Records")
    rejection_reason = fields.Text(string="Reason for Rejection", required=True)

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        context = self.env.context
        if "draft_record_ids" in fields_list and context.get("active_model") == "draft.record":
            res["draft_record_ids"] = [(6, 0, context.get("active_ids") or [])]
        return res

    def confirm_rejection(self):
        self.ensure_one()
        self.draft_record_ids._do_reject(self.rejection_reason)
        return {"type": "ir.actions.act_window_close"}
