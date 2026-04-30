# -*- coding: utf-8 -*-

from odoo import api, models


class AccountMoveSend(models.AbstractModel):
    _inherit = 'account.move.send'

    @api.model
    def _get_invoice_extra_attachments(self, move):
        attachments = super()._get_invoice_extra_attachments(move)
        if move.einvoice_journal and move.einvoice_document:
            attachments |= move._get_or_create_einvoice_zip_attachment()
        return attachments
