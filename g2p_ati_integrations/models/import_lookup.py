from odoo import api, fields, models

CATEGORIES = [
    ("region", "Region"),
    ("zone", "Zone"),
    ("woreda", "Woreda"),
    ("kebele", "Kebele"),
    ("language", "Language"),
    ("id_type", "ID Type"),
    ("crop", "Crop"),
    ("livestock_type", "Livestock Type"),
    ("illness", "Illness Type"),
    ("season", "Season"),
    ("machinery", "Machinery"),
    ("water_source", "Water Source"),
    ("hh_income", "Household Income Type"),
    ("finance_access", "Finance Access"),
    ("commodity", "Primary Commodity"),
    ("cooperative_union", "Cooperative Union"),
    ("primary_cooperative", "Primary Cooperative"),
]

# Location levels: each one's parent category.
PARENT_CATEGORY = {"zone": "region", "woreda": "zone", "kebele": "woreda"}


class G2PImportLookup(models.Model):
    """Master data (regions, zones, crops, ...) used by imported records and drafts."""

    _name = "g2p.import.lookup"
    _description = "Imported Records Master Data"
    _order = "category, name"

    category = fields.Selection(CATEGORIES, required=True, index=True)
    code = fields.Char(index=True, help="Code sent to the registry; defaults to the name.")
    name = fields.Char(required=True, index=True)
    parent_id = fields.Many2one("g2p.import.lookup", string="Parent", index=True, ondelete="restrict")
    child_ids = fields.One2many("g2p.import.lookup", "parent_id", string="Children")
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ("category_code_uniq", "unique(category, code)", "The code must be unique within its category."),
    ]

    @api.model
    def _match(self, category, value, parent=None):
        """Find the entry of `category` whose name or code is `value` (case-insensitive)."""
        if not value or not isinstance(value, str) or not value.strip():
            return self.browse()
        value = value.strip()
        domain = [("category", "=", category), "|", ("name", "=ilike", value), ("code", "=ilike", value)]
        if parent:
            domain.append(("parent_id", "=", parent.id))
        return self.search(domain, limit=1)
