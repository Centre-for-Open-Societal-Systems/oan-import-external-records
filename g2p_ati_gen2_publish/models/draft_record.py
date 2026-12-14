import logging
import uuid

from odoo import fields, models

_logger = logging.getLogger(__name__)

# Draft selection field -> registry attribute holding the same (upper-cased) code.
UPPER_CODE_FIELDS = {
    "has_national_id": "has_national_id",
    "has_personal_phone": "has_personal_phone",
    "hh_is_household_head": "hh_is_household_head",
    "education": "education_level_ati",
    "martial_status": "marital_status_ati",
    "other_farmer_in_hh": "other_farmer_in_hh",
    "other_family_member_own_land": "other_family_member_own_land",
    "is_farmer": "is_farmer",
    "farming_type": "farming_type",
    "is_disabled": "is_disabled",
    "is_member_of_primary_cooperative": "is_member_of_primary_cooperative",
    "is_member_of_cooperative_union": "is_member_of_cooperative_union",
    "is_member_in_farmer_cluster": "is_member_in_farmer_cluster",
    "role_in_farmer_cluster": "role_in_farmer_cluster",
    "access_to_machinery": "access_to_machinery",
    "irrigation_types": "irrigation_type",
    "do_you_use_fertilizer": "do_you_use_fertilizer",
    "do_you_use_pesticide": "do_you_use_pesticide",
    "do_you_use_insecticide": "do_you_use_insecticide",
    "do_you_use_improved_seed": "do_you_use_improved_seed",
    "has_finance_access": "has_finance_access",
    "land_ownership": "land_ownership_summary",
}
PLAIN_FIELDS = {
    "first_name_amh": "first_name_amh",
    "family_name_amh": "family_name_amh",
    "gf_name_amh": "gf_name_amh",
    "first_name_other": "first_name_other",
    "family_name_other": "family_name_other",
    "gf_name_other": "gf_name_other",
    "birthdate_ec": "birthdate_ec",
    "age": "age",
    "is_psnp_user": "is_psnp_user",
    "father_included": "father_included",
    "mother_included": "mother_included",
    "size_of_family": "size_of_family",
    "number_of_children_in_family": "number_of_children_in_family",
    "number_of_males_in_family": "number_of_males_in_family",
    "number_of_females_in_family": "number_of_females_in_family",
    "amount_fertilizer_utilized": "amount_fertilizer_utilized",
    "amount_pesticide_utilized": "amount_pesticide_utilized",
    "amount_insecticide_utilized": "amount_insecticide_utilized",
    "amount_improved_seed_utilized": "amount_improved_seed_utilized",
    "total_land_area": "total_land_area",
    "total_land_owned_area": "total_land_owned_area",
    "total_land_rent_area": "total_land_rent_area",
    "total_land_crop_sharing_area": "total_land_crop_sharing_area",
}
CODE_FIELDS = {
    "primary_language_id": "primary_language_code",
    "primary_cooperative_id": "primary_cooperative_code",
    "cooperative_union_id": "cooperative_union_code",
    "primary_commodity_id": "primary_commodity_code",
}
CODE_LIST_FIELDS = {
    "machinery_type_ids": "machinery_type_codes",
    "crop_water_source_ids": "crop_water_source_codes",
    "livestock_water_source_ids": "livestock_water_source_codes",
    "finance_access_ids": "finance_access_codes",
    "hh_income_type_ids": "hh_income_type_codes",
}


# farmer-registry: ID line type (by name) -> farmer field.
REGISTRY_ID_FIELDS = {
    "UID": "foundational_id",
    "FIN": "foundational_id",
    "FAN": "foundational_id",
    "RID": "rid",
    "FARMER ODK ACK ID": "odk_farmer_id",
    "MEMBER ODK ACK ID": "odk_member_id",
}
# farmer-registry GENDER master data codes.
REGISTRY_GENDER = {"male": "Male", "female": "Female"}


def _yes_no(value):
    return {"yes": True, "no": False}.get(value)


def _upper(value):
    return value.upper() if value else None


def _code(record):
    if not record:
        return None
    return record.code or record.name


def _date(value):
    return fields.Date.to_string(value) if value else None


class G2PDraftRecord(models.Model):
    _inherit = "draft.record"

    gen2_publish_log_ids = fields.One2many("g2p.gen2.publish.log", "draft_record_id", string="Registry Deliveries")

    def action_submit(self):
        res = super().action_submit()
        self._gen2_send_on("submit")
        return res

    def action_publish(self):
        res = super().action_publish()
        self._gen2_send_on("publish")
        return res

    def _gen2_send_on(self, event):
        Log = self.env["g2p.gen2.publish.log"]
        if Log._is_enabled() and Log._send_on() == event:
            for draft in self:
                Log._enqueue(draft)

    # ------------------------------------------------------------ DCI mapping
    def _gen2_additional_attributes(self):
        attrs = {}
        for field_name, attr in UPPER_CODE_FIELDS.items():
            attrs[attr] = _upper(self[field_name])
        for field_name, attr in PLAIN_FIELDS.items():
            value = self[field_name]
            # Odoo returns False for empty non-boolean fields; the registry wants null.
            if self._fields[field_name].type == "boolean":
                attrs[attr] = bool(value)
            else:
                attrs[attr] = value if value not in (False, "") else None
        for field_name, attr in CODE_FIELDS.items():
            attrs[attr] = _code(self[field_name])
        for field_name, attr in CODE_LIST_FIELDS.items():
            records = self[field_name]
            attrs[attr] = [_code(r) for r in records] if records else None

        national_id = self.reg_ids[:1]
        value = national_id.value or ""
        attrs["national_id_masked"] = ("*" * max(len(value) - 4, 0)) + value[-4:] if value else None
        attrs["farmer_display_id"] = None
        attrs["latitude"] = self.latitude or None
        attrs["longitude"] = self.longitude or None
        # Kept in the raw ingest payload for traceability; the registry stores
        # location as a master-data geo id.
        for loc in ("region", "zone", "woreda", "kebele"):
            attrs[f"{loc}_name"] = self[f"{loc}_id"].name or None
        attrs["odoo_draft_id"] = self.id
        return attrs

    def _gen2_farm_details(self):
        farms = [
            {
                "place": {"name": land.land_id or "Land"},
                "land": {
                    "land_id": land.land_id or None,
                    "area": land.total_land_area or None,
                    "ownership_type": _upper(land.ownership_type),
                    "kebele_code": _code(land.land_kebele_id),
                    "certificate_provided": bool(land.certficate_provided),
                    "remark": land.remark or None,
                },
                "farming_activities": [],
            }
            for land in self.land_information_ids
        ]
        crops = [
            {
                "crop_code": _code(c.crop_id),
                "crop": c.crop_id.name or None,
                "planted_date": _date(c.collected_gc),
                "planted_date_ec": c.collected_ec or None,
                "season_code": _code(c.season_id),
                "is_diseased": _upper(c.is_diseased),
                "illness_type_codes": [_code(i) for i in c.illness_type_ids] or None,
            }
            for c in self.crop_information_ids
        ]
        animals = [
            {
                "type_code": _code(lv.livestock_type_id),
                "type": lv.livestock_type_id.name or None,
                "count": lv.number_of_livestock or None,
                "collected_date": _date(lv.collected_gc),
                "collected_date_ec": lv.collected_ec or None,
                "season_code": _code(lv.season_id),
                "is_diseased": _upper(lv.is_diseased),
                "illness_type_codes": [_code(i) for i in lv.illness_type_ids] or None,
            }
            for lv in self.livestock_information_ids
        ]
        if crops or animals:
            # In the registry Crop and Livestock rows are children of a Land; with 0 or 2+
            # lands it cannot pick the parent itself. Drafts do not link crops/livestock to
            # a land, so attach them to the first land, or to a placeholder land if none.
            if not farms:
                farms.append(
                    {
                        "place": {"name": "Farm"},
                        "land": {"remark": "Unspecified land (crops/livestock recorded without a land)"},
                        "farming_activities": [],
                    }
                )
            farms[0]["farming_activities"].append({"crop_production": crops, "animal_production": animals})
        # Explicit registry record ids so child rows can reference their land.
        for farm in farms:
            farm["land"]["record_id"] = str(uuid.uuid4())
        parent_id = farms[0]["land"]["record_id"] if farms else None
        for row in crops + animals:
            row["land_record_id"] = parent_id
        return farms

    def _gen2_build_dci_record(self):
        """One DCI reg_record for this draft, in the payload format chosen in Settings."""
        self.ensure_one()
        if self.env["g2p.gen2.publish.log"]._payload_format() == "ati_gen2":
            return self._gen2_build_ati_record()
        return self._gen2_build_farmer_registry_record()

    def _gen2_build_ati_record(self):
        """Map this farmer draft to one DCI reg_record (see dci_to_ati_farmer.json.j2 in ati-extension)."""
        self.ensure_one()
        phones = [
            {"phone_number": p.phone_no, "phone_type": p.phone_type or None}
            for p in self.phone_number_ids
            if p.phone_no
        ]
        return {
            "registration_date": _date(fields.Date.context_today(self)),
            "famer_personal_details": {
                "demographic_info": {
                    "name": {
                        "first_name": self.given_name or None,
                        # Ethiopian naming: middle = father's name, last = grandfather's name
                        "middle_name": self.family_name or None,
                        "last_name": self.gf_name_eng or None,
                    },
                    "gender": _upper(self.gender),
                    "date_of_birth": _date(self.birthdate),
                    "identifier": {"identifier_type": "FARMER_ID", "identifier_value": None},
                },
                "phone_numbers": phones or None,
            },
            "farm_details": self._gen2_farm_details(),
            "additional_attributes": self._gen2_additional_attributes(),
        }

    # ------------------------------------------------- Farmer Registry format
    def _gen2_build_farmer_registry_record(self):
        """DCI reg_record whose data is named after the farmer-registry fields.

        The standard DCI parts (name, gender, birth date, identifiers, registration
        date, farm places) are what farmer-registry's dci_to_openg2p_farmer.json.j2
        reads; `farmer_registry` holds every field, grouped by farmer-registry
        register, under that register's field names.
        """
        self.ensure_one()
        today = _date(fields.Date.context_today(self))
        ids = self._gen2_registry_ids()
        identifiers = [
            {"identifier_type": kind, "identifier_value": ids[field]}
            for kind, field in (("UIN", "foundational_id"), ("RID", "rid"))
            if ids.get(field)
        ]
        lands = self._gen2_registry_lands()
        first_land_id = lands[0]["land_id"] if lands else None
        return {
            "registration_date": today,
            "famer_personal_details": {
                "demographic_info": {
                    "name": {
                        "first_name": self.given_name or None,
                        "middle_name": self.family_name or None,
                        "last_name": self.gf_name_eng or None,
                    },
                    "gender": _upper(self.gender),
                    "date_of_birth": _date(self.birthdate),
                    "identifier": identifiers,
                },
                "phone_numbers": [
                    {"phone_number": p.phone_no, "phone_type": p.phone_type or None}
                    for p in self.phone_number_ids
                    if p.phone_no
                ]
                or None,
            },
            "farm_details": [
                {
                    "place": {
                        "name": land["land_id"] or "Land",
                        "geo": {"latitude": self.latitude or None, "longitude": self.longitude or None},
                    }
                }
                for land in lands
            ],
            "farmer_registry": {
                "farmer": self._gen2_registry_farmer(ids, today),
                "farmer_phones": self._gen2_registry_phones(),
                "household": self._gen2_registry_household(),
                "membership_details": self._gen2_registry_membership(),
                "farm_inputs": self._gen2_registry_farm_inputs(),
                "lands": lands,
                "crops": [
                    {
                        "land_id": first_land_id,
                        "commodity": _code(c.crop_id),
                        "planted_date": _date(c.collected_gc),
                        "planted_date_ec": c.collected_ec or None,
                        "season": _code(c.season_id),
                        "is_diseased": _yes_no(c.is_diseased),
                        "disease_type": [_code(i) for i in c.illness_type_ids] or None,
                    }
                    for c in self.crop_information_ids
                ],
                "livestock": [
                    {
                        "land_id": first_land_id,
                        "livestock_type": _code(lv.livestock_type_id),
                        "head_count": lv.number_of_livestock or None,
                        "collected_date": _date(lv.collected_gc),
                        "collected_date_ec": lv.collected_ec or None,
                        "season": _code(lv.season_id),
                        "is_diseased": _yes_no(lv.is_diseased),
                        "disease_type": [_code(i) for i in lv.illness_type_ids] or None,
                    }
                    for lv in self.livestock_information_ids
                ],
            },
        }

    def _gen2_registry_ids(self):
        """ID lines -> farmer-registry ID fields, by ID type name."""
        ids = {}
        for reg_id in self.reg_ids:
            field = REGISTRY_ID_FIELDS.get((reg_id.id_type_id.name or "").strip().upper())
            if field and reg_id.value and field not in ids:
                ids[field] = reg_id.value
                if field == "foundational_id":
                    ids["foundational_id_expiry_date"] = _date(reg_id.expiry_date)
        return ids

    def _gen2_registry_farmer(self, ids, today):
        income_codes = [_code(r) for r in self.hh_income_type_ids]
        source_dbs = self.source_db_ids.mapped("display_name")
        return {
            "first_name": self.given_name or None,
            "middle_name": self.family_name or None,
            "last_name": self.gf_name_eng or None,
            "first_name_amharic": self.first_name_amh or None,
            "father_name_amharic": self.family_name_amh or None,
            "grandfather_name_amharic": self.gf_name_amh or None,
            "first_name_local": self.first_name_other or None,
            "middle_name_local": self.family_name_other or None,
            "last_name_local": self.gf_name_other or None,
            "gender": REGISTRY_GENDER.get(self.gender),
            "birth_date": _date(self.birthdate),
            "birth_date_ec": self.birthdate_ec or None,
            "estimated_age": int(self.age) if (self.age or "").strip().isdigit() else None,
            "language_spoken": _code(self.primary_language_id),
            "education_level": self.education or None,
            "marital_status": self.martial_status or None,
            "disabled": _yes_no(self.is_disabled),
            "has_personal_phone": _yes_no(self.has_personal_phone),
            "has_national_id": _yes_no(self.has_national_id),
            "national_id_masked": self._gen2_national_id_masked(),
            "is_psnp_user": self.is_psnp_user,
            "is_farmer": _yes_no(self.is_farmer),
            "farming_type": self.farming_type or None,
            "is_household_head": _yes_no(self.hh_is_household_head),
            "income_sources": income_codes or None,
            "source_of_income": (
                (income_codes[0] if income_codes[0] in ("crop", "livestock") else "other") if income_codes else None
            ),
            "latitude": self.latitude or None,
            "longitude": self.longitude or None,
            "region_name": self.region_id.name or None,
            "zone_name": self.zone_id.name or None,
            "woreda_name": self.woreda_id.name or None,
            "kebele_name": self.kebele_id.name or None,
            "registration_date": today,
            "total_land_area": self.total_land_area or None,
            "total_land_owned_area": self.total_land_owned_area or None,
            "total_land_rent_area": self.total_land_rent_area or None,
            "total_land_crop_sharing_area": self.total_land_crop_sharing_area or None,
            "land_ownership": self.land_ownership or None,
            "foundational_id": ids.get("foundational_id"),
            "rid": ids.get("rid"),
            "odk_farmer_id": ids.get("odk_farmer_id"),
            "odk_member_id": ids.get("odk_member_id"),
            "legacy_id": f"odoo-draft-{self.id}",
            "import_source": ", ".join(source_dbs) or None,
            # Not in farmer-registry yet: new fields it has to add to keep these.
            "foundational_id_expiry_date": ids.get("foundational_id_expiry_date"),
            "import_sources": source_dbs or None,
            "enrichment_status": self.validation_status.name or None,
            "enrichment_remark": self.status_remark or None,
        }

    def _gen2_national_id_masked(self):
        value = self.reg_ids[:1].value or ""
        return ("*" * max(len(value) - 4, 0)) + value[-4:] if value else None

    def _gen2_registry_phones(self):
        phones = self.phone_number_ids.filtered("phone_no")
        primary = phones.filtered(lambda p: p.phone_type == "primary")[:1] or phones[:1]
        return [
            {
                "phone_number": p.phone_no,
                "phone_type": p.phone_type or None,
                "is_primary": p == primary,
                "country_code": "ETH",
                # Not in farmer-registry yet (new field).
                "date_collected": _date(p.date_collected),
            }
            for p in phones
        ]

    def _gen2_registry_household(self):
        return {
            "size_of_group": self.size_of_family or None,
            "number_of_children": self.number_of_children_in_family or None,
            "number_of_male_members": self.number_of_males_in_family or None,
            "number_of_female_members": self.number_of_females_in_family or None,
            "father_included": self.father_included,
            "mother_included": self.mother_included,
            "other_land_owner": _yes_no(self.other_family_member_own_land),
            "other_farmer_in_household": _yes_no(self.other_farmer_in_hh),
        }

    def _gen2_registry_membership(self):
        return {
            "is_primary_cooperative_member": _yes_no(self.is_member_of_primary_cooperative),
            "primary_cooperative_name": _code(self.primary_cooperative_id),
            "is_cooperative_union_member": _yes_no(self.is_member_of_cooperative_union),
            "cooperative_union_name": _code(self.cooperative_union_id),
            "is_farmer_cluster_member": _yes_no(self.is_member_in_farmer_cluster),
            "farmer_cluster_role": self.role_in_farmer_cluster or None,
            "primary_commodity": _code(self.primary_commodity_id),
        }

    def _gen2_registry_farm_inputs(self):
        return {
            "fertilizer_use": _yes_no(self.do_you_use_fertilizer),
            "amount_fertilizer_utilized": self.amount_fertilizer_utilized or None,
            "pesticide_use": _yes_no(self.do_you_use_pesticide),
            "amount_pesticide_utilized": self.amount_pesticide_utilized or None,
            "insecticide_use": _yes_no(self.do_you_use_insecticide),
            "amount_insecticide_utilized": self.amount_insecticide_utilized or None,
            "improved_seed_use": _yes_no(self.do_you_use_improved_seed),
            "amount_improved_seed_utilized": self.amount_improved_seed_utilized or None,
            "access_to_machinery": _yes_no(self.access_to_machinery),
            "machinery_types": [_code(r) for r in self.machinery_type_ids] or None,
            "irrigation_type": self.irrigation_types or None,
            "water_sources": [_code(r) for r in self.crop_water_source_ids] or None,
            "livestock_water_sources": [_code(r) for r in self.livestock_water_source_ids] or None,
            "access_to_finance": _yes_no(self.has_finance_access),
            "finance_access_types": [_code(r) for r in self.finance_access_ids] or None,
        }

    def _gen2_registry_lands(self):
        return [
            {
                "land_id": land.land_id or None,
                "area_in_hectare": land.total_land_area or None,
                "land_size": land.total_land_area or None,
                "unit": "HECTARE",
                "land_ownership_type": land.ownership_type or None,
                "land_kebele": _code(land.land_kebele_id),
                "certificate_provided": bool(land.certficate_provided),
                "remark": land.remark or None,
                "current_land_use": land.current_land_use or None,
                "soil_fertility": land.soil_fertility or None,
                "means_of_acquisition": land.means_of_acquisition or None,
                "year_of_acquisition": land.year_of_acquisition.year if land.year_of_acquisition else None,
            }
            for land in self.land_information_ids
        ]
