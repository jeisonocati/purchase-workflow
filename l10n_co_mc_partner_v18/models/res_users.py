# -*- coding: utf-8 -*-

from odoo import api, fields, models, tools, _


class ResUsers(models.Model):
    _inherit = 'res.users'

    @api.onchange('partner_id')
    def _get_login(self):
        if self.partner_id:
            self.login = self.partner_id.email
