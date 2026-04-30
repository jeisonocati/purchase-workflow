# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import AccessError, ValidationError


class ResCompany(models.Model):
    _inherit = 'res.company'

    connection_pos_id = fields.Many2one('connection.server', string='Connection POS Electr.')
