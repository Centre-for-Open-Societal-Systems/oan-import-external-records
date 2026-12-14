from datetime import date

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

YES_NO = [("yes", "Yes"), ("no", "No")]


def _lookup_m2o(category, string, **kwargs):
    return fields.Many2one(
        "g2p.import.lookup", string=string, domain=[("category", "=", category)], ondelete="restrict", **kwargs
    )


def _lookup_m2m(category, relation, string):
    return fields.Many2many(
        "g2p.import.lookup", relation, "record_id", "lookup_id", string=string, domain=[("category", "=", category)]
    )


class G2PDraftRecord(models.Model):
    _inherit = "draft.record"

    # ------------------------------------------------------------------ names
    gf_name_eng = fields.Char(string="Grand Father's Name", tracking=True)
    first_name_amh = fields.Char(string="First Name (Amharic)")
    family_name_amh = fields.Char(string="Father's Name (Amharic)")
    gf_name_amh = fields.Char(string="Grand Father's Name (Amharic)")
    first_name_other = fields.Char(string="First Name (Other)")
    family_name_other = fields.Char(string="Father's Name (Other)")
    gf_name_other = fields.Char(string="Grand Father's Name (Other)")

    # --------------------------------------------------------------- personal
    gender = fields.Selection([("male", "Male"), ("female", "Female")], tracking=True)
    birthdate = fields.Date(string="Date of Birth")
    birthdate_ec = fields.Char(string="Date of Birth (EC)", help="YYYY-MM-DD")
    age = fields.Char()
    is_disabled = fields.Selection(YES_NO, string="Are you disabled?")
    education = fields.Selection(
        [
            ("illiterate", "Illiterate"),
            ("read_write", "Read and Write"),
            ("basic", "Basic"),
            ("intermediary", "Intermediary"),
            ("higher_education", "Higher Education"),
        ],
        string="Educational Level",
    )
    martial_status = fields.Selection(
        [("single", "Single"), ("married", "Married"), ("divorced", "Divorced"), ("widowed", "Widowed")],
        string="Marital Status",
    )
    primary_language_id = _lookup_m2o("language", "Primary Language")
    has_personal_phone = fields.Selection(YES_NO, string="Do you have a personal phone number?")
    phone_number_ids = fields.One2many("g2p.draft.phone", "draft_id", string="Phone Numbers")
    phone = fields.Char(compute="_compute_phone", store=True, readonly=True)
    has_national_id = fields.Selection(YES_NO, string="Do you have a national ID?")
    reg_ids = fields.One2many("g2p.draft.reg.id", "draft_id", string="IDs")

    # --------------------------------------------------------------- location
    region_id = _lookup_m2o("region", "Region", tracking=True)
    zone_id = _lookup_m2o("zone", "Zone")
    woreda_id = _lookup_m2o("woreda", "Woreda")
    kebele_id = _lookup_m2o("kebele", "Kebele")
    latitude = fields.Float(digits=(10, 7))
    longitude = fields.Float(digits=(10, 7))

    # -------------------------------------------------------------- household
    hh_is_household_head = fields.Selection(YES_NO, string="Are you a household head?")
    hh_income_type_ids = _lookup_m2m("hh_income", "g2p_draft_hh_income_rel", "Household Income")
    is_psnp_user = fields.Boolean(string="PSNP User")
    father_included = fields.Boolean()
    mother_included = fields.Boolean()
    number_of_males_in_family = fields.Integer(string="Number of Males in the Family")
    number_of_females_in_family = fields.Integer(string="Number of Females in the Family")
    number_of_children_in_family = fields.Integer(string="Number of Children in the Family")
    size_of_family = fields.Integer(
        string="Family Size", compute="_compute_size_of_family", store=True, readonly=False
    )
    other_farmer_in_hh = fields.Selection(YES_NO, string="Is there another farmer in the household?")
    other_family_member_own_land = fields.Selection(YES_NO, string="Other Family Member Owns Land")

    # ------------------------------------------------------------- membership
    is_member_of_primary_cooperative = fields.Selection(YES_NO, string="Is member of a primary cooperative?")
    primary_cooperative_id = _lookup_m2o("primary_cooperative", "Primary Cooperative")
    is_member_of_cooperative_union = fields.Selection(YES_NO, string="Is member of a cooperative union?")
    cooperative_union_id = _lookup_m2o("cooperative_union", "Cooperative Union")
    is_member_in_farmer_cluster = fields.Selection(YES_NO, string="Is member of a farmer cluster?")
    primary_commodity_id = _lookup_m2o("commodity", "Primary Commodity")
    role_in_farmer_cluster = fields.Selection(
        [
            ("lead", "Lead"),
            ("deputy", "Deputy"),
            ("secretary", "Secretary"),
            ("accountant", "Accountant"),
            ("member", "Member"),
        ],
        string="Role in Farmer Cluster",
    )

    # ------------------------------------------------------------------- farm
    is_farmer = fields.Selection(YES_NO, string="Are you a farmer?")
    farming_type = fields.Selection(
        [
            ("crop_farming", "Crop Farming"),
            ("livestock_farming", "Livestock Farming"),
            ("mixed_farming", "Mixed Farming"),
        ]
    )
    land_information_ids = fields.One2many("g2p.draft.land", "draft_id", string="Land")
    crop_information_ids = fields.One2many("g2p.draft.crop", "draft_id", string="Crops")
    livestock_information_ids = fields.One2many("g2p.draft.livestock", "draft_id", string="Livestock")
    total_land_area = fields.Float(compute="_compute_land_totals", store=True, digits=(16, 6))
    total_land_owned_area = fields.Float(
        string="Total Owned Land", compute="_compute_land_totals", store=True, digits=(16, 6)
    )
    total_land_rent_area = fields.Float(
        string="Total Rented Land", compute="_compute_land_totals", store=True, digits=(16, 6)
    )
    total_land_crop_sharing_area = fields.Float(
        string="Total Crop Sharing Land", compute="_compute_land_totals", store=True, digits=(16, 6)
    )
    land_ownership = fields.Selection(
        [("owner", "Owner"), ("tenant", "Tenant"), ("hybrid", "Hybrid")],
        compute="_compute_land_totals",
        store=True,
    )
    crop_water_source_ids = _lookup_m2m(
        "water_source", "g2p_draft_crop_water_source_rel", "Water Sources for Crops"
    )
    livestock_water_source_ids = _lookup_m2m(
        "water_source", "g2p_draft_livestock_water_source_rel", "Water Sources for Livestock"
    )
    irrigation_types = fields.Selection([("pump", "Pump"), ("canal", "Canal")], string="Irrigation Type")

    # ------------------------------------------------------------ farm inputs
    access_to_machinery = fields.Selection(YES_NO, string="Do you use machinery?")
    machinery_type_ids = _lookup_m2m("machinery", "g2p_draft_machinery_rel", "Machinery Used")
    do_you_use_fertilizer = fields.Selection(YES_NO, string="Do you use fertilizer?")
    amount_fertilizer_utilized = fields.Float(string="Fertilizer Used (qt)")
    do_you_use_pesticide = fields.Selection(YES_NO, string="Do you use pesticide?")
    amount_pesticide_utilized = fields.Float(string="Pesticide Used")
    do_you_use_insecticide = fields.Selection(YES_NO, string="Do you use insecticide?")
    amount_insecticide_utilized = fields.Float(string="Insecticide Used")
    do_you_use_improved_seed = fields.Selection(YES_NO, string="Do you use improved seed?")
    amount_improved_seed_utilized = fields.Float(string="Improved Seed Used (qt)")

    # ---------------------------------------------------------------- finance
    has_finance_access = fields.Selection(YES_NO, string="Do you have financial access?")
    finance_access_ids = _lookup_m2m("finance_access", "g2p_draft_finance_access_rel", "Finance Access")

    # ----------------------------------------------------------------- import
    import_record_id = fields.Many2one("g2p.imported.record", string="Import Record", index=True)
    source = fields.Json(related="import_record_id.source")
    source_db_ids = fields.Many2many(related="import_record_id.source_db_ids", string="Source DBs")
    validation_status = fields.Many2one(
        "g2p.validation.status",
        string="Enrichment Status",
        group_expand="_read_group_validation_status",
        tracking=True,
    )
    status_remark = fields.Text()

    # --------------------------------------------------------------- computes
    @api.depends("given_name", "family_name", "gf_name_eng")
    def _compute_name(self):
        return super()._compute_name()

    def _name_parts(self):
        return [self.given_name, self.family_name, self.gf_name_eng]

    @api.depends("phone_number_ids.phone_no", "phone_number_ids.phone_type", "phone_number_ids.sequence")
    def _compute_phone(self):
        for record in self:
            phones = record.phone_number_ids.filtered("phone_no")
            primary = phones.filtered(lambda p: p.phone_type == "primary")[:1] or phones[:1]
            record.phone = primary.phone_no or False

    @api.depends("number_of_males_in_family", "number_of_females_in_family")
    def _compute_size_of_family(self):
        for record in self:
            record.size_of_family = (record.number_of_males_in_family or 0) + (record.number_of_females_in_family or 0)

    @api.depends("land_information_ids.total_land_area", "land_information_ids.ownership_type")
    def _compute_land_totals(self):
        for record in self:
            lands = record.land_information_ids

            def area(ownership, lands=lands):
                return sum(lands.filtered(lambda land: land.ownership_type == ownership).mapped("total_land_area"))

            record.total_land_area = sum(lands.mapped("total_land_area"))
            record.total_land_owned_area = area("owner")
            record.total_land_rent_area = area("tenant")
            record.total_land_crop_sharing_area = area("crop_share")
            owns = "owner" in lands.mapped("ownership_type")
            rents = "tenant" in lands.mapped("ownership_type")
            record.land_ownership = "hybrid" if owns and rents else "owner" if owns else "tenant" if rents else False

    @api.model
    def _read_group_validation_status(self, statuses, domain, order):
        return statuses.search([], order=order)

    # -------------------------------------------------------------- onchanges
    @api.onchange("region_id")
    def _onchange_region_id(self):
        if self.zone_id.parent_id != self.region_id:
            self.zone_id = False

    @api.onchange("zone_id")
    def _onchange_zone_id(self):
        if self.woreda_id.parent_id != self.zone_id:
            self.woreda_id = False

    @api.onchange("woreda_id")
    def _onchange_woreda_id(self):
        if self.kebele_id.parent_id != self.woreda_id:
            self.kebele_id = False

    @api.onchange("birthdate")
    def _onchange_birthdate(self):
        if self.birthdate:
            today = date.today()
            born = self.birthdate
            self.age = str(today.year - born.year - ((today.month, today.day) < (born.month, born.day)))

    @api.onchange("is_member_of_primary_cooperative")
    def _onchange_is_member_of_primary_cooperative(self):
        if self.is_member_of_primary_cooperative != "yes":
            self.primary_cooperative_id = False

    @api.onchange("is_member_of_cooperative_union")
    def _onchange_is_member_of_cooperative_union(self):
        if self.is_member_of_cooperative_union != "yes":
            self.cooperative_union_id = False

    @api.onchange("is_member_in_farmer_cluster")
    def _onchange_is_member_in_farmer_cluster(self):
        if self.is_member_in_farmer_cluster != "yes":
            self.role_in_farmer_cluster = False
            self.primary_commodity_id = False

    @api.constrains("number_of_children_in_family", "size_of_family")
    def _check_children_count(self):
        for record in self:
            if (
                record.number_of_children_in_family
                and record.size_of_family
                and record.number_of_children_in_family > record.size_of_family
            ):
                raise ValidationError(_("Number of children must not exceed family size."))

    # --------------------------------------------------------------- workflow
    @api.model
    def _workflow_fields(self):
        return super()._workflow_fields() | {"validation_status", "status_remark"}

    def _check_before_submit(self):
        super()._check_before_submit()
        if not self.region_id:
            raise UserError(_("Before submitting, add the region and location data of %s.", self.name or _("the farmer")))
        if self.phone_number_ids.filtered(lambda p: not p.phone_type):
            raise UserError(_("Phone number type should be set for all phone numbers before submitting."))

    def _get_submit_approvers(self):
        """Approvers whose regions and languages match the imported record's assignment."""
        approvers = super()._get_submit_approvers()
        import_record = self.sudo().import_record_id
        region_ids = set(import_record.assigned_region.ids)
        language_ids = set(import_record.assigned_languages.ids)
        if not region_ids and not language_ids:
            return approvers.browse()

        def matches(user):
            partner = user.partner_id.sudo()
            if region_ids and not region_ids & set(partner.asigned_region.ids):
                return False
            if language_ids and not language_ids & set(partner.language_skills.ids):
                return False
            return True

        return approvers.filtered(matches)

    def action_change_state(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Change State"),
            "res_model": "change.state.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"active_model": self._name, "active_id": self.id, "active_ids": self.ids},
        }


class G2PDraftLineMixin(models.AbstractModel):
    _name = "g2p.draft.line.mixin"
    _description = "Draft Record Line"

    draft_id = fields.Many2one("draft.record", required=True, index=True, ondelete="cascade")
    sequence = fields.Integer(default=10)

    def _check_draft_editable(self):
        # Lines follow the lock of their draft (submitted: approvers only, published: nobody).
        if not self.env.su:
            self.draft_id.check_access_rule("write")
            for draft in self.draft_id:
                if draft.state == "published" or (
                    draft.state == "submitted"
                    and not self.env.user.has_group("g2p_draft_publish.group_int_approver")
                ):
                    raise UserError(_("The lines of %s cannot be changed in its current state.", draft.name))

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._check_draft_editable()
        return records

    def write(self, vals):
        self._check_draft_editable()
        return super().write(vals)

    def unlink(self):
        self._check_draft_editable()
        return super().unlink()


class G2PDraftPhone(models.Model):
    _name = "g2p.draft.phone"
    _inherit = "g2p.draft.line.mixin"
    _description = "Draft Phone Number"
    _order = "sequence, id"
    _rec_name = "phone_no"

    phone_no = fields.Char(string="Phone Number", required=True)
    phone_type = fields.Selection(
        [("primary", "Primary"), ("secondary", "Secondary"), ("other", "Other")],
        string="Type",
        required=True,
        default="primary",
    )
    date_collected = fields.Date()


class G2PDraftRegId(models.Model):
    _name = "g2p.draft.reg.id"
    _inherit = "g2p.draft.line.mixin"
    _description = "Draft Registrant ID"
    _order = "sequence, id"
    _rec_name = "value"

    id_type_id = _lookup_m2o("id_type", "ID Type", required=True)
    value = fields.Char(required=True)
    expiry_date = fields.Date()

    @api.onchange("id_type_id", "value")
    def _onchange_value(self):
        if not (self.id_type_id and self.value):
            return
        duplicate = (
            self.sudo()
            .search([("id_type_id", "=", self.id_type_id.id), ("value", "=", self.value), ("id", "!=", self._origin.id)], limit=1)
        )
        if duplicate:
            return {
                "warning": {
                    "title": _("Duplicate ID"),
                    "message": _("%s already has this %s.", duplicate.draft_id.name, self.id_type_id.name),
                }
            }


class G2PDraftLand(models.Model):
    _name = "g2p.draft.land"
    _inherit = "g2p.draft.line.mixin"
    _description = "Draft Land"
    _order = "sequence, id"
    _rec_name = "land_id"

    land_id = fields.Char(string="Land ID")
    total_land_area = fields.Float(string="Area (ha)", digits=(16, 6), required=True, default=0.0)
    ownership_type = fields.Selection(
        [("owner", "Owner"), ("tenant", "Tenant"), ("crop_share", "Crop Share"), ("family_gift", "Family Gift")],
        required=True,
        default="owner",
    )
    land_kebele_id = _lookup_m2o("kebele", "Kebele")
    other_land_kebele = fields.Char(
        string="Other Kebele", help="The land's kebele, typed when it is not in the Kebele list."
    )
    certficate_provided = fields.Boolean(string="Certificate Provided")
    land_certificate = fields.Binary(string="Land Certificate", attachment=True)
    land_certificate_filename = fields.Char(string="Land Certificate File Name")
    current_land_use = fields.Char()
    soil_fertility = fields.Char()
    means_of_acquisition = fields.Char()
    year_of_acquisition = fields.Date()
    remark = fields.Char()


class G2PDraftCrop(models.Model):
    _name = "g2p.draft.crop"
    _inherit = "g2p.draft.line.mixin"
    _description = "Draft Crop"
    _order = "sequence, id"
    _rec_name = "crop_id"

    crop_id = _lookup_m2o("crop", "Crop", required=True)
    collected_gc = fields.Date(string="Planted Date (GC)")
    collected_ec = fields.Char(string="Planted Date (EC)")
    season_id = _lookup_m2o("season", "Season")
    is_diseased = fields.Selection(YES_NO, string="Affected by Illness?")
    illness_type_ids = fields.Many2many(
        "g2p.import.lookup",
        "g2p_draft_crop_illness_rel",
        "crop_id",
        "lookup_id",
        string="Illness",
        domain=[("category", "=", "illness")],
    )


class G2PDraftLivestock(models.Model):
    _name = "g2p.draft.livestock"
    _inherit = "g2p.draft.line.mixin"
    _description = "Draft Livestock"
    _order = "sequence, id"
    _rec_name = "livestock_type_id"

    livestock_type_id = _lookup_m2o("livestock_type", "Livestock Type", required=True)
    number_of_livestock = fields.Integer(string="Number", required=True, default=1)
    collected_gc = fields.Date(string="Collected Date (GC)")
    collected_ec = fields.Char(string="Collected Date (EC)")
    season_id = _lookup_m2o("season", "Season")
    is_diseased = fields.Selection(YES_NO, string="Affected by Illness?")
    illness_type_ids = fields.Many2many(
        "g2p.import.lookup",
        "g2p_draft_livestock_illness_rel",
        "livestock_id",
        "lookup_id",
        string="Illness",
        domain=[("category", "=", "illness")],
    )
