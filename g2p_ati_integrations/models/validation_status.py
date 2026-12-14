from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class G2PValidationStatus(models.Model):
    _name = "g2p.validation.status"
    _description = "Enrichment Status"
    _order = "sequence, id"
    _fold_name = "fold"

    name = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    fold = fields.Boolean(string="Folded in Kanban", default=False)

    @api.constrains("name")
    def _check_unique_name(self):
        for record in self:
            if self.search_count([("id", "!=", record.id), ("name", "=ilike", record.name)]):
                raise ValidationError(_("The name must be unique."))
