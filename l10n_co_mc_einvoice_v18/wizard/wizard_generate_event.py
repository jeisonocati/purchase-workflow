# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import date_utils

import base64


class WizardGenerateEvent(models.TransientModel):
    _name = 'wizard.generate.event'
    _description = 'Aceptar / Rechazar Factura'

    def done_invoice(self):
        self.ensure_one()

    def cancel_invoice(self):
        self.ensure_one()

    def action_event_move(self):
        active_id = self.env.context.get('active_id')
        context = dict(self._context or {})
        if active_id:
            documentds_ids = self.env['account.move'].browse(context.get('active_ids'))
        for documentds_id in documentds_ids:
            documentds_id.get_generate_event()
            self.env.cr.commit()

    def get_generate_event_done(self):
        active_id = self.env.context.get('active_id')
        context = dict(self._context or {})
        if active_id:
            documentds_ids = self.env['account.move'].browse(context.get('active_ids'))
        for documentds_id in documentds_ids:
            documentds_id.get_generate_event_done()
            self.env.cr.commit()

    def get_generate_event_reject(self):
        active_id = self.env.context.get('active_id')
        context = dict(self._context or {})
        if active_id:
            documentds_ids = self.env['account.move'].browse(context.get('active_ids'))
        for documentds_id in documentds_ids:
            documentds_id.get_generate_event_reject()
            self.env.cr.commit()
