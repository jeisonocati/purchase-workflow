# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class ResPartnerCIIU(models.Model):
    _name = 'res.partner.ciiu'
    _description = 'Related CIIU in Partner'

    partner_id = fields.Many2one('res.partner', string='Partner', readonly=True)
    ciiu_id = fields.Many2one('res.ciiu', "CIIU")
