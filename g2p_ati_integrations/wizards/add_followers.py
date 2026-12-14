from odoo import _, models
from odoo.exceptions import UserError
from odoo.tools import is_html_empty


class Invite(models.TransientModel):
    _inherit = "mail.wizard.invite"

    def add_followers_for_multiple_records(self):
        """Add the selected followers to every selected imported record."""
        if not self.env.user.email:
            raise UserError(_("Unable to post message, please configure the sender's email address."))
        active_model = self.env.context.get("active_model")
        active_ids = self.env.context.get("active_ids")
        if not active_model or not active_ids:
            raise UserError(_("No active model or records specified in the context."))

        email_from = self.env.user.email_formatted
        documents = self.env[active_model].browse(active_ids)
        model_name = self.env["ir.model"]._get(active_model).display_name
        for wizard in self:
            new_partners = wizard.partner_ids - documents.sudo().mapped("message_partner_ids")
            documents.message_subscribe(partner_ids=new_partners.ids)
            if wizard.notify and wizard.message and not is_html_empty(wizard.message):
                for document in documents:
                    message_values = wizard._prepare_message_values(document, model_name, email_from)
                    message_values["partner_ids"] = new_partners.ids
                    document.message_notify(**message_values)
        return {"type": "ir.actions.act_window_close"}
