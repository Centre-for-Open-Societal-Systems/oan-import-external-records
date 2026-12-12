import logging

from odoo import _, api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

STATES = [
    ("draft", "Draft"),
    ("submitted", "Submitted"),
    ("published", "Published"),
    ("rejected", "Rejected"),
]


class G2PDraftRecord(models.Model):
    _name = "draft.record"
    _description = "Draft Records"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc, id desc"

    name = fields.Char(compute="_compute_name", store=True, index=True)
    given_name = fields.Char(string="First Name", tracking=True)
    family_name = fields.Char(string="Father's Name", tracking=True)
    addl_name = fields.Char(string="Additional Name")
    phone = fields.Char(tracking=True)

    state = fields.Selection(STATES, default="draft", required=True, index=True, tracking=True, copy=False)
    rejection_reason = fields.Text(string="Rejection Reason", copy=False)

    @api.depends("given_name", "family_name", "addl_name")
    def _compute_name(self):
        for record in self:
            record.name = record._compose_name()

    def _name_parts(self):
        return [self.given_name, self.family_name, self.addl_name]

    def _compose_name(self):
        return " ".join(part.strip() for part in self._name_parts() if part and part.strip()).upper() or False

    # ------------------------------------------------------------------ locking
    @api.model
    def _workflow_fields(self):
        """Fields the workflow may change on a submitted or published record."""
        return {"state", "rejection_reason"} | {
            name for name in self._fields if name.startswith(("message_", "activity_", "website_message"))
        }

    def write(self, vals):
        if not self.env.su and set(vals) - self._workflow_fields():
            is_approver = self.env.user.has_group("g2p_draft_publish.group_int_approver")
            for record in self:
                if record.state == "published":
                    raise UserError(_("Published records cannot be changed."))
                if record.state == "submitted" and not is_approver:
                    raise UserError(_("Only approvers can change a submitted record."))
        return super().write(vals)

    def unlink(self):
        if not self.env.su and any(record.state == "published" for record in self):
            raise UserError(_("Published records cannot be deleted."))
        return super().unlink()

    # ----------------------------------------------------------------- workflow
    def action_submit(self):
        if any(record.state not in ("draft", "rejected") for record in self):
            raise UserError(_("Only draft or rejected records can be submitted."))
        for record in self:
            record._check_before_submit()
        self.write({"state": "submitted", "rejection_reason": False})
        for record in self:
            record._close_activities()
            approvers = record._get_submit_approvers()
            record._schedule_todo(
                approvers, _("Record Submitted For Approval"), _("Record has been submitted for approval.")
            )
            if approvers:
                record.sudo().message_post(
                    body=_("Record submitted for approval."),
                    subject=_("Record Submitted"),
                    message_type="notification",
                    partner_ids=approvers.partner_id.ids,
                )
        return True

    def action_publish(self):
        if any(record.state != "submitted" for record in self):
            raise UserError(_("Only submitted records can be published."))
        self.write({"state": "published"})
        for record in self:
            record._close_activities()
            owner = record.create_uid
            record.sudo().message_post(
                body=_("Record has been published."),
                subject=_("Record Published"),
                message_type="notification",
                partner_ids=owner.partner_id.ids if owner else [],
            )
        return True

    def action_reject(self):
        if any(record.state != "submitted" for record in self):
            raise UserError(_("Only submitted records can be rejected."))
        return {
            "name": _("Confirm Rejection"),
            "type": "ir.actions.act_window",
            "res_model": "reject.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"active_model": self._name, "active_id": self[:1].id, "active_ids": self.ids},
        }

    def _do_reject(self, reason):
        self.write({"state": "rejected", "rejection_reason": reason})
        for record in self:
            record.message_post(body=_("Record rejected: %s", reason))
            record._close_activities()
            record._schedule_todo(
                record.create_uid,
                _("Record Rejected"),
                _("Reason: %s. Please review and submit again.", reason),
            )

    def _check_before_submit(self):
        """Hook: raise UserError when the record is not ready to be submitted."""
        self.ensure_one()

    def _get_submit_approvers(self):
        """Users asked to review a submitted record."""
        self.ensure_one()
        return self.env.ref("g2p_draft_publish.group_int_approver").users

    # --------------------------------------------------------------- activities
    def _close_activities(self):
        activities = self.sudo().activity_ids
        if activities:
            activities.action_done()

    def _schedule_todo(self, users, summary, note):
        self.ensure_one()
        todo = self.env.ref("mail.mail_activity_data_todo")
        for user in users:
            self.sudo().activity_schedule(activity_type_id=todo.id, summary=summary, note=note, user_id=user.id)
