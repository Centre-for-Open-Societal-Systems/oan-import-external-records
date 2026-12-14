import json
import logging
import uuid

import requests

from odoo import api, fields, models
from odoo.modules.registry import Registry

from .partner_signature import sign_message

_logger = logging.getLogger(__name__)

PARAM_PREFIX = "g2p_ati_gen2_publish."
MAX_ATTEMPTS = 5
INGEST_PATH = "/partner/ingest_data"
# The Farmer Registry's signed intake data model for this import (farmer-registry docs/imported-records-intake.md).
INTAKE_FORMAT = "farmer_intake"
INTAKE_DATA_MODEL = "IMPORTED_RECORDS_TO_FARMER_INTAKE"
INTAKE_SENDER_ID = "ati-imported-records-partner"


class Gen2PublishLog(models.Model):
    """One delivery of a farmer draft to the Registry Partner API (ingest_data)."""

    _name = "g2p.gen2.publish.log"
    _description = "Gen2 Publish Delivery"
    _order = "id desc"
    _rec_name = "message_id"

    message_id = fields.Char(required=True, readonly=True, index=True, copy=False,
                             help="DCI header.message_id sent to the registry")
    farmer_name = fields.Char(string="Farmer", readonly=True)
    draft_record_id = fields.Many2one("draft.record", readonly=True, index=True, ondelete="set null")
    endpoint_url = fields.Char(readonly=True)
    payload = fields.Text(readonly=True)
    state = fields.Selection(
        [("pending", "Pending"), ("success", "Accepted"), ("failed", "Failed")],
        default="pending",
        required=True,
        readonly=True,
        index=True,
    )
    attempts = fields.Integer(readonly=True)
    http_status = fields.Integer(string="HTTP Status", readonly=True)
    ack_status = fields.Char(string="Registry ACK", readonly=True)
    correlation_id = fields.Char(readonly=True, index=True,
                                 help="Registry ingest correlation id (incoming_raw_data.ingest_correlation_id)")
    response_body = fields.Text(readonly=True)
    error = fields.Text(readonly=True)
    sent_at = fields.Datetime(readonly=True)

    # ------------------------------------------------------------------ config
    @api.model
    def _param(self, key, default=None):
        return self.env["ir.config_parameter"].sudo().get_param(PARAM_PREFIX + key, default)

    @api.model
    def _is_enabled(self):
        return self._param("enabled", "False") in ("True", "1", "true")

    @api.model
    def _send_on(self):
        """Workflow step that sends the draft: "submit" or "publish" (approval)."""
        return self._param("send_on", "publish")

    @api.model
    def _payload_format(self):
        """"farmer_intake" (signed Farmer registration intake), "farmer_registry" (field names of
        farmer-registry) or "ati_gen2" (ATI Gen2 registry)."""
        return self._param("payload_format", "farmer_registry")

    @api.model
    def _is_intake(self):
        return self._payload_format() == INTAKE_FORMAT

    @api.model
    def _data_model(self):
        if self._is_intake():
            return self._param("intake_data_model") or INTAKE_DATA_MODEL
        return self._param("data_model") or "DCI"

    @api.model
    def _intake_sender_id(self):
        return self._param("intake_sender_id") or INTAKE_SENDER_ID

    @api.model
    def _ingest_url(self):
        base = (self._param("partner_api_url") or "").rstrip("/")
        return f"{base}{INGEST_PATH}" if base else ""

    # ----------------------------------------------------------------- payload
    @api.model
    def _build_intake_envelope(self, draft, message_id):
        """An IMPORTED_RECORDS_TO_FARMER_INTAKE message, unsigned: the signature is made at each send, since
        it lives 300 seconds at most. Only message.search_response[0].data.reg_records[0] is
        read, and only its sections."""
        now = fields.Datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")
        return {
            "header": {
                "version": "1.0.0",
                "message_id": message_id,
                "message_ts": now,
                "action": "on-search",
                "sender_id": self._intake_sender_id(),
                "receiver_id": self._param("receiver_id") or "farmer-registry",
                "total_count": 1,
                "signature_algorithm": "RS256",
            },
            "message": {
                "transaction_id": message_id,
                "search_response": [
                    {
                        "reference_id": message_id,
                        "timestamp": now,
                        "status": "succ",
                        "data": {
                            "version": "1.0.0",
                            "reg_type": "Farmer",
                            "reg_record_type": "Farmer",
                            "reg_records": [draft._gen2_build_intake_record()],
                        },
                    }
                ],
            },
        }

    @api.model
    def _build_envelope(self, draft, message_id):
        if self._is_intake():
            return self._build_intake_envelope(draft, message_id)
        """DCI envelope as expected by the ATI registry key paths and semantic patterns:
        sender at $.body.header.sender_id, record at
        $.body.message.search_response[0].data.reg_records[0] with reg_type=Farmer."""
        now = fields.Datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")
        return {
            "signature": self._param("signature") or "unsigned",
            "header": {
                "version": "1.0.0",
                "message_id": message_id,
                "message_ts": now,
                "action": "on-search",
                "sender_id": self._param("sender_id") or "ati-odoo",
                "receiver_id": self._param("receiver_id") or "ati-registry",
                "total_count": 1,
            },
            "message": {
                "transaction_id": message_id,
                "search_response": [
                    {
                        "reference_id": f"odoo-draft-{draft.id}",
                        "timestamp": now,
                        "status": "succ",
                        "data": {
                            "version": "1.0.0",
                            "reg_type": "Farmer",
                            "reg_record_type": "Farmer",
                            "reg_records": [draft._gen2_build_dci_record()],
                        },
                    }
                ],
            },
        }

    @api.model
    def _enqueue(self, draft):
        """Store the delivery with its payload and send it once the workflow transaction commits."""
        message_id = str(uuid.uuid4())
        envelope = self._build_envelope(draft, message_id)
        log = self.sudo().create(
            {
                "message_id": message_id,
                "farmer_name": draft.name,
                "draft_record_id": draft.id,
                "endpoint_url": self._ingest_url(),
                "payload": json.dumps(envelope, ensure_ascii=False, indent=2, default=str),
            }
        )
        dbname, log_id = self.env.cr.dbname, log.id

        @self.env.cr.postcommit.add
        def _send_after_commit():
            try:
                with Registry(dbname).cursor() as cr:
                    env = api.Environment(cr, 1, {})
                    env["g2p.gen2.publish.log"].browse(log_id)._send()
            except Exception:
                _logger.exception("Gen2 publish: delivery %s could not be sent after commit", log_id)

        return log

    # -------------------------------------------------------------------- send
    def _send(self):
        url = self._ingest_url()
        params = {"data_model": self._data_model()}
        timeout = int(self._param("timeout", "30") or 30)
        for log in self:
            vals = {"attempts": log.attempts + 1, "endpoint_url": url}
            try:
                if not url:
                    raise ValueError("Partner API URL is not configured")
                resp = requests.post(
                    url,
                    params=params,
                    data=log._signed_body(),
                    headers={"Content-Type": "application/json"},
                    timeout=timeout,
                )
                vals.update(http_status=resp.status_code, response_body=resp.text[:10000])
                vals.update(self._parse_ack(resp))
            except Exception as e:  # network errors, timeouts, bad config
                vals.update(state="failed", error=str(e))
            log.write(vals)
            _logger.info(
                "Gen2 publish: message %s for farmer %s -> %s (correlation %s, %s)",
                log.message_id, log.farmer_name, vals.get("state"),
                vals.get("correlation_id"), vals.get("error") or vals.get("http_status"),
            )

    def _signed_body(self):
        """The body to POST: a signed intake message gets a fresh signature at each send (a
        retry keeps its message id, so the registry answers with the first correlation id)."""
        self.ensure_one()
        envelope = json.loads(self.payload)
        header = envelope.get("header") or {}
        if header.get("signature_algorithm") == "RS256":
            envelope["signature"] = sign_message(
                self._param("intake_private_key"), self._param("intake_key_id"),
                header.get("sender_id"), header.get("message_id"), envelope.get("message"))
        return json.dumps(envelope, ensure_ascii=False, default=str).encode("utf-8")

    @api.model
    def _parse_ack(self, resp):
        """The partner API answers 200 for both success and errors; read the body.
        Success: {"message": {"ack_status": "ACK", "correlation_id": ...}}"""
        if resp.status_code == 401:
            return {"state": "failed", "error": "HTTP 401: the registry refused the signature (unsigned, "
                    "expired, unknown key id or inactive partner)"}
        try:
            body = resp.json()
        except ValueError:
            return {"state": "failed", "error": f"HTTP {resp.status_code}: non-JSON response"}
        message = body.get("message") if isinstance(body, dict) else None
        if isinstance(message, dict):
            ack = message.get("ack_status")
            err = message.get("error") or {}
            if resp.ok and ack == "ACK":
                return {"state": "success", "ack_status": ack, "error": False,
                        "correlation_id": message.get("correlation_id"),
                        "sent_at": fields.Datetime.now()}
            return {"state": "failed", "ack_status": ack,
                    "error": err.get("message") or err.get("code") or f"ack_status={ack}"}
        errors = body.get("errors") if isinstance(body, dict) else None
        if errors:
            return {"state": "failed", "error": "; ".join(
                f"{e.get('code')}: {e.get('message')}" for e in errors if isinstance(e, dict))}
        header = body.get("response_header") if isinstance(body, dict) else None
        if isinstance(header, dict) and header.get("response_status") == "SUCCESS":
            payload = (body.get("response_body") or {}).get("response_payload") or {}
            return {"state": "success", "ack_status": "SUCCESS", "error": False,
                    "correlation_id": payload.get("correlation_id"), "sent_at": fields.Datetime.now()}
        if isinstance(header, dict):
            return {"state": "failed", "error": header.get("response_error_message") or "Registry error"}
        return {"state": "failed", "error": f"HTTP {resp.status_code}: unexpected response"}

    def action_retry(self):
        self._send()
        return True

    @api.model
    def _cron_retry_failed(self):
        logs = self.search(
            [("state", "in", ("pending", "failed")), ("attempts", "<", MAX_ATTEMPTS)], limit=100
        )
        logs._send()
