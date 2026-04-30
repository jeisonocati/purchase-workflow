# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import date_utils

import base64


class GenerateDSWizard(models.TransientModel):
    _name = 'generate.ds.wizard'
    _description = 'Do and Send Document Sop Wizard'

    def action_ds_generate_move(self):
        active_id = self.env.context.get('active_id')
        context = dict(self._context or {})
        if active_id:
            documentds_ids = self.env['account.move'].browse(context.get('active_ids'))
        for documentds_id in documentds_ids:
            documentds_id.action_ds_generate()
            self.env.cr.commit()
