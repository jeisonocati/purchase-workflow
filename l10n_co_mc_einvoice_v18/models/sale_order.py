# -*- coding: utf-8 -*-

from datetime import datetime
from dateutil.relativedelta import relativedelta

from odoo import models, fields, api, _
from odoo.exceptions import AccessError, ValidationError


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def _create_invoices(self, grouped=False, final=False, date=None):
        res = super()._create_invoices(
            grouped=grouped,
            final=final,
            date=date)
        res._onchange_partner_id()
        if res:
            for so in self:
                for move in res:
                    if so.city_id:
                        move.write({'invoice_payment_term_id': so.payment_term_id.id, 'narration': so.note})        
        return res
