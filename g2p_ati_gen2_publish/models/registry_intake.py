"""Farmer draft -> Farmer Registry "Farmer registration" intake (data model IMPORTED_RECORDS_TO_FARMER_INTAKE).

The registry saves the sections as they are: field names are the intake form's, values are
the registry's Master Data codes (farmer-registry docs/imported-records-intake.md). The registry maps
no codes, so every code sent here is one its Master Data holds; a value it refuses leaves
the intake as a draft with the reason in its remarks, for staff to fix.
"""
import base64
import mimetypes

from odoo import fields, models

IMPORT_SOURCE = "Imported Records"
GENDER = {"male": "Male", "female": "Female"}
# LAND_OWNERSHIP_TYPE has owner, tenant, crop_share (and hybrid for the farmer's summary).
# A family gift is land the farmer owns; the remark keeps how it was acquired.
LAND_OWNERSHIP = {"owner": "owner", "tenant": "tenant", "crop_share": "crop_share", "family_gift": "owner"}
# ID line type (by name) -> intake identity field. A UID is the Fayda FAN (16 digits) or FIN (12).
ODK_FARMER_ID_TYPES = {"FARMER ODK ACK ID"}
RID_TYPES = {"RID"}
FAYDA_TYPES = {"UID", "FAN", "FIN"}
HEAD_RELATIONSHIP = "Head"  # RELATIONSHIP_TO_HEAD
MAX_LANDS = 20


def _yes_no(value):
    return {"yes": True, "no": False}.get(value)


def _code(record):
    return (record.code or record.name) if record else None


def _date(value):
    return fields.Date.to_string(value) if value else None


def _digits(value):
    return "".join(str(value or "").split())


def _whole_number(value):
    text = str(value or "").strip()
    try:
        return int(float(text)) if text else None
    except ValueError:
        return None


def _phone(value):
    """The number as the registry's ODK channel stores it: no spaces or dashes, no +251."""
    phone = str(value or "").strip().replace(" ", "").replace("-", "")
    for prefix in ("+251", "251"):
        if phone.startswith(prefix):
            return phone[len(prefix):]
    return phone


def _clean(record):
    """Leave out what was not answered; the registry then keeps its own default."""
    return {key: value for key, value in record.items() if value is not None and value != "" and value != []}


class G2PDraftRecordRegistryIntake(models.Model):
    _inherit = "draft.record"

    def _gen2_build_intake_record(self):
        """The reg_record of an IMPORTED_RECORDS_TO_FARMER_INTAKE message: {"sections": {...}}."""
        self.ensure_one()
        sections = {
            "farmer_household_lookup": [_clean({"is_household_head": _yes_no(self.hh_is_household_head)})],
            "farmer_identity": [self._gen2_intake_identity()],
            "farmer_personal_details": [self._gen2_intake_personal()],
            "farmer_phones": self._gen2_intake_phones(),
            "farmer_socio_economic_health": [self._gen2_intake_socio_economic()],
            "farmer_location": [self._gen2_intake_location()],
            "farmer_lands": self._gen2_intake_lands(),
        }
        if self.hh_is_household_head == "yes":
            head = self._gen2_intake_head_member()
            sections["hh_members"] = [head]
            sections["household_information"] = [self._gen2_intake_household(head)]
        return {"sections": {name: rows for name, rows in sections.items() if rows and rows != [{}]}}

    # ------------------------------------------------------------- sections
    def _gen2_intake_identity(self):
        ids = self._gen2_intake_ids()
        source_dbs = self.source_db_ids.mapped("display_name")
        creator = self.create_uid
        return _clean({
            # Where the record comes from: the channel and the source databases.
            "import_source": IMPORT_SOURCE,
            "import_sources": source_dbs,
            "enrichment_status": self.validation_status.name or None,
            "enrichment_remark": self.status_remark or None,
            "enumerator_name": creator.name or None,
            "enumerator_user_id": creator.login or None,
            "data_collection_date": _date(self.create_date),
            "has_national_id": _yes_no(self.has_national_id),
            **ids,
        })

    def _gen2_intake_ids(self):
        """ID lines -> foundational_id (FAN), fin (FIN), rid and odk_farmer_id, first of each."""
        ids = {}
        for reg_id in self.reg_ids:
            kind = (reg_id.id_type_id.name or "").strip().upper()
            value = _digits(reg_id.value) if kind in RID_TYPES | FAYDA_TYPES else (reg_id.value or "").strip()
            if not value:
                continue
            if kind in RID_TYPES:
                ids.setdefault("rid", value)
            elif kind in ODK_FARMER_ID_TYPES:
                ids.setdefault("odk_farmer_id", value)
            elif kind in FAYDA_TYPES:
                # The Fayda ID takes the FAN; a 12-digit FIN is the farmer's fin. Any other
                # value stays the Fayda ID, so the form's rule reports it rather than losing it.
                field = "fin" if len(value) == 12 else "foundational_id"
                if field not in ids:
                    ids[field] = value
                    if field == "foundational_id" and reg_id.expiry_date:
                        ids["foundational_id_expiry_date"] = _date(reg_id.expiry_date)
        return ids

    def _gen2_intake_personal(self):
        language = _code(self.primary_language_id)
        return _clean({
            "first_name": self.given_name,
            "middle_name": self.family_name,
            "last_name": self.gf_name_eng,
            "first_name_amharic": self.first_name_amh,
            "father_name_amharic": self.family_name_amh,
            "grandfather_name_amharic": self.gf_name_amh,
            "first_name_local": self.first_name_other,
            "middle_name_local": self.family_name_other,
            "last_name_local": self.gf_name_other,
            "gender": GENDER.get(self.gender),
            "birth_date": _date(self.birthdate),
            "birth_date_ec": self.birthdate_ec or None,
            "estimated_age": _whole_number(self.age),
            # The primary language is the mother tongue, and the language the local names are in.
            "mother_tongue": language,
            "language_spoken": language,
            "marital_status": self.martial_status or None,
            "education_level": self.education or None,
            "has_personal_phone": _yes_no(self.has_personal_phone),
        })

    def _gen2_intake_phones(self):
        phones = self.phone_number_ids.filtered("phone_no")
        primary = phones.filtered(lambda p: p.phone_type == "primary")[:1] or phones[:1]
        return [
            _clean({
                "phone_number": _phone(p.phone_no),
                "phone_type": p.phone_type or None,
                "country_code": "ET",
                "is_primary": p == primary,
                # Primary and secondary numbers are the farmer's own; "other" is someone else's.
                "is_own_phone": p.phone_type != "other",
                "date_collected": _date(p.date_collected),
            })
            for p in phones
        ]

    def _gen2_intake_socio_economic(self):
        income = [_code(r) for r in self.hh_income_type_ids]
        # Odoo keeps an unanswered count as 0: the counts are sent once the family has members,
        # and then a 0 (no children, say) is an answer.
        counted = bool(self.size_of_family)
        return _clean({
            "family_size": self.size_of_family or None,
            "family_male_members": self.number_of_males_in_family if counted else None,
            "family_female_members": self.number_of_females_in_family if counted else None,
            "family_children": self.number_of_children_in_family if counted else None,
            "is_psnp_user": self.is_psnp_user,
            "farming_type": self.farming_type or None,
            "is_farmer": _yes_no(self.is_farmer),
            "disabled": _yes_no(self.is_disabled),
            "income_sources": income or None,
            "source_of_income": income[0] if len(income) == 1 else None,
        })

    def _gen2_intake_location(self):
        hierarchy = []
        for level in ("region", "zone", "woreda", "kebele"):
            unit = self[f"{level}_id"]
            if not unit:
                break  # a level is only meaningful under the one above it
            hierarchy.append({"level_mnemonic": level.upper(), "level_value_id": _code(unit),
                              "level_value_mnemonic": unit.name})
        record = {}
        if hierarchy:
            record["geo_lowest_level_value_id"] = hierarchy[-1]["level_value_id"]
            # An object, as the registry's file import sends it (the column is jsonb).
            record["geo_code_hierarchy_json"] = {"hierarchy": hierarchy}
        record["latitude"] = self.latitude or None
        record["longitude"] = self.longitude or None
        return _clean(record)

    def _gen2_intake_lands(self):
        lands = []
        for land in self.land_information_ids[:MAX_LANDS]:
            remark = land.remark or ""
            if land.ownership_type == "family_gift":
                remark = "; ".join(filter(None, ["Family gift", remark]))
            lands.append(_clean({
                # Each land's own reference in the message; the registry gives it an id.
                "land_ref": f"land-{land.id}",
                "land_id": (land.land_id or "")[:50] or None,
                "land_ownership_type": LAND_OWNERSHIP.get(land.ownership_type, land.ownership_type),
                "land_size": land.total_land_area or None,
                "unit": "HECTARE",
                # The kebele from Master Data, else the one typed when the list did not have it.
                "land_kebele": _code(land.land_kebele_id) or (land.other_land_kebele or "").strip() or None,
                "certificate_storage_id": self._gen2_intake_file(land.land_certificate,
                                                                 land.land_certificate_filename),
                "farming_type": self.farming_type or None,
                "remark": remark or None,
            }))
        return lands

    def _gen2_intake_head_member(self):
        return _clean({
            "first_name": self.given_name,
            "middle_name": self.family_name,
            "last_name": self.gf_name_eng,
            "first_name_local": self.first_name_other,
            "middle_name_local": self.family_name_other,
            "last_name_local": self.gf_name_other,
            "first_name_amharic": self.first_name_amh,
            "father_name_amharic": self.family_name_amh,
            "grandfather_name_amharic": self.gf_name_amh,
            "gender": GENDER.get(self.gender),
            "estimated_age": _whole_number(self.age),
            "birth_date": _date(self.birthdate),
            "is_head": True,
            "relationship_to_the_head": HEAD_RELATIONSHIP,
        })

    def _gen2_intake_household(self, head):
        """The head's household, as the registry's ODK channel builds it: the family counts as
        answered, but never fewer than the members listed (the registry refuses that)."""
        size = max(self.size_of_family or 0, 1)
        listed = {"Male": int(head.get("gender") == "Male"), "Female": int(head.get("gender") == "Female")}
        males, females = self.number_of_males_in_family, self.number_of_females_in_family
        if males < listed["Male"] or females < listed["Female"]:
            males, females = listed["Male"], listed["Female"]
        children = self.number_of_children_in_family
        return _clean({
            "household_head": self.name,
            "size_of_group": size,
            "number_of_children": children if 0 <= children <= size else None,
            "number_of_male_members": males,
            "number_of_female_members": females,
            "father_included": self.father_included,
            "mother_included": self.mother_included,
            "other_land_owner": _yes_no(self.other_family_member_own_land),
            "other_farmer_in_household": _yes_no(self.other_farmer_in_hh),
        })

    @staticmethod
    def _gen2_intake_file(data, filename):
        """An inline file the registry stores as a registry document: {"__type": "File", ...}."""
        if not data:
            return None
        content = data if isinstance(data, bytes) else str(data).encode()
        name = filename or "land_certificate"
        kind = mimetypes.guess_type(name)[0]
        if not kind:
            from odoo.tools.mimetypes import guess_mimetype

            kind = guess_mimetype(base64.b64decode(content))
        return {"__type": "File", "name": name, "type": kind, "data": content.decode("ascii")}
