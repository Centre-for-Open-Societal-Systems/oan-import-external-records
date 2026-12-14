# OAN Import External Records

Odoo 17 modules to review imported farmer records, turn them into farmer drafts,
approve them, and send them to the OpenG2P Registry (Gen2). They run on plain
Odoo 17 Community, with no other OpenG2P modules.

| Module | What it does | Depends on |
|---|---|---|
| `g2p_draft_publish` | Draft records with a submit / publish / reject workflow and roles | `base`, `mail`, `web` |
| `g2p_ati_integrations` | Imported records, farmer drafts (land, crop, livestock, phones, IDs) and master data | `g2p_draft_publish` |
| `g2p_ati_gen2_publish` | Sends farmer drafts to the Registry Partner API and logs each delivery | `g2p_ati_integrations` |

## Run with Docker

Requires Docker with Compose.

```bash
docker compose up -d --build
docker compose run --rm odoo odoo -d oan -i g2p_ati_gen2_publish --stop-after-init
```

Open http://localhost:8069 and log in to database `oan` as `admin` / `admin`
(change the password after the first login). Installing `g2p_ati_gen2_publish`
installs the other two modules.

Use another port with `ODOO_PORT=8070 docker compose up -d`.

### After changing the modules

```bash
docker compose up -d --build
docker compose run --rm odoo odoo -d oan -u g2p_draft_publish,g2p_ati_integrations,g2p_ati_gen2_publish --stop-after-init
docker compose restart odoo
```

### Stop / remove

```bash
docker compose down        # keep the database
docker compose down -v     # also delete the database and filestore
```

## Configure

- **Users**: Settings → Users → *Draft Publish* role: **User** (data entry),
  **Draft Approver**, or **Admin**. Give approvers their regions and languages
  on their contact (Imported Records → Configurations → Data Integration Users).
- **Master data**: Imported Records → Configurations → Master Data.
- **Gen2 registry**: Imported Records → Configurations → Settings. Turn on
  *Send farmers to the Registry*, set the Partner API URL (for example
  `http://partner-api:8000`) and choose whether to send on publish or on submit.
  Deliveries are listed under Configurations → Registry Deliveries.
- **Payload format** (same Settings page):
  - **Farmer Registry intake (signed)**: each farmer becomes a new *Farmer registration*
    intake in the Farmer Registry, through its Partner API data model
    `IMPORTED_RECORDS_TO_FARMER_INTAKE` (contract: farmer-registry `docs/imported-records-intake.md`). The
    message is signed RS256: set the *Partner ID* (default `ati-imported-records-partner`), the
    *Key ID* and the *Private Key (PEM)* whose public key is registered for that
    partner in the registry's Partner Management. The registry records the source:
    `import_source` `Imported Records` (no id of its own), the source databases,
    the enrichment status and the draft's creator.
  - **Farmer Registry** (default): the farmer's data goes in a `farmer_registry`
    block, grouped by farmer-registry register (`farmer`, `farmer_phones`,
    `household`, `membership_details`, `farm_inputs`, `lands`, `crops`,
    `livestock`) under farmer-registry field names. Name, gender, birth date,
    Fayda IDs and farm places are also in the standard DCI parts.
    Fields farmer-registry does not have yet, and must add to keep them:
    `foundational_id_expiry_date`, `import_sources`, `enrichment_status`,
    `enrichment_remark` (farmer) and `date_collected` (phones).
  - **ATI Gen2 registry**: the `additional_attributes` payload read by the
    `ati-extension` inbound template.

## Without Docker

Copy the three module folders into a directory on your Odoo 17 `addons_path`,
update the apps list and install **ATI Gen2 Publish**.
