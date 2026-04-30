# -*- coding: utf-8 -*-

from datetime import date
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError, AccessError, ValidationError


class EDiscountDS(models.Model):
    _name = 'ediscount.ds'
    _description = "E-Discount DS"

    # 16.3.6 Códigos de descuento
    name = fields.Text('Name', required=True)
    code = fields.Char('Code', required=True)

    def name_get(self):
        return [(adjustment_ds.id, '%s - %s' %
                 (adjustment_ds.code, adjustment_ds.name)) for adjustment_ds in self]
