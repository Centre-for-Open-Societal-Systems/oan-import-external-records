# OpenG2P Draft Publish

Draft records with a review workflow, built only on Odoo core (`base`, `mail`, `web`).

- **Draft → Submitted → Published**, or **Submitted → Rejected → (fix) → Submitted**.
- Roles (Settings → Users → *Draft Publish*): **User** creates and submits drafts,
  **Draft Approver** publishes or rejects them, **Admin** sees everything.
- Submitted records can only be changed by approvers; published records are locked.
- Approvers get a to-do activity when a record is submitted; the creator gets one
  when it is rejected.

Other modules extend `draft.record` with their own data and hook into the workflow
through `action_submit`, `action_publish`, `_check_before_submit` and
`_get_submit_approvers`.
