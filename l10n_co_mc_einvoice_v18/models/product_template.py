# -*- coding: utf-8 -*-

from datetime import date
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError, AccessError, ValidationError


class ProductTemplate(models.Model):
    _inherit= 'product.template'
    

    email_fe = fields.Char(string='Email FE')
    obligation_ids = fields.One2many('type.obligation.partner', 'partner_id', string='Responsabilidades fiscales')
    einvice_payment_id = fields.Many2one('mode.payment.einvoice', string='mode payment einvoice')
    type_operation = fields.Many2one('type.operation', string='Operation Type')
