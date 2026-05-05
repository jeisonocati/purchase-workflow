# -*- coding: utf-8 -*-

from datetime import date
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError, AccessError, ValidationError


class ProductTemplate(models.Model):
    _inherit= 'product.template'
    

    @api.constrains('default_code')
    def get_default_code_unique(self):
        for product in self:
            if product.default_code:
                product_id = self.env['product.template'].search([('default_code', '=', product.default_code), ('id', '!=', product.id)])
                if product_id:
                    raise ValidationError(_('The product already exists with the Default Code ' + ' - ' + product_id.name))