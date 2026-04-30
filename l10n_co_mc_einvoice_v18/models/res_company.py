# -*- coding: utf-8 -*-

from datetime import date
from dateutil.relativedelta import relativedelta

from odoo import models, fields, api, _
from odoo.exceptions import AccessError, ValidationError


class ResCompany(models.Model):
    _inherit = 'res.company'

    connection_id = fields.Many2one('connection.server', string='Connection Invoice. Electr.')
    einvoice_header = fields.Char(string="Header eInvoice Report")
    einvoice_footer = fields.Char(string="Footer eInvoice Report")
    resolution_dian_emails_partner = fields.Many2many('res.partner', string='Emails to notify expiration of resolution DIAN')
    days_resolution_dian_expiration_notice = fields.Integer(string='Days resolution DIAN expiration notice')
    automated_email_sending_in_fe = fields.Boolean(string="Automated email sending in Electronic bill", default=True)
