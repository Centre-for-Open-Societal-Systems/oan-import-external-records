FROM odoo:17.0

# The three Imported Records modules, on the image's extra addons path.
USER root
COPY --chown=odoo:odoo g2p_draft_publish /mnt/extra-addons/g2p_draft_publish
COPY --chown=odoo:odoo g2p_ati_integrations /mnt/extra-addons/g2p_ati_integrations
COPY --chown=odoo:odoo g2p_ati_gen2_publish /mnt/extra-addons/g2p_ati_gen2_publish
COPY --chown=odoo:odoo config/odoo.conf /etc/odoo/odoo.conf
USER odoo
