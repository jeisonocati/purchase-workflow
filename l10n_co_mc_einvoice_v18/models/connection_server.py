# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class ConnectionServer(models.Model):
    _name = 'connection.server'
    _description = 'Connection Server'
    _inherit = ['mail.thread']

    def _get_dian_sequence(self):
        list_dian_sequence = []
        rec_dian_sequence = self.env['ir.sequence'].search([('active', '=', True)])
        for sequence in rec_dian_sequence:
            list_dian_sequence.append((str(sequence.id), sequence.name))
        return list_dian_sequence    

    name = fields.Char('Name Connection', required=True)
    type = fields.Selection([
        ('2', 'Test'),
        ('1', 'Production')
    ], required=True, string='Type', default='1')
    software_code = fields.Char('Software Identification Code', required=True)
    pin_software = fields.Char('Software PIN', required=True)
    software_password = fields.Char('Software Password')
    test_set_id = fields.Char(string='ID set de pruebas')
    connection_url = fields.Char('Connection URL', required=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('active', 'Active'),
        ('inactive', 'Inactive')
    ], string="Status", required=True, tracking=True, default='draft')
    company_id = fields.Many2one('res.company', string='Company', required=True,
                                 default=lambda self: self.env['res.company']._company_default_get('account.account'))
    certificate_id = fields.Many2one('einvoice.certificate', string='Certificate', required=True)
    sequence_id = fields.Many2one('ir.sequence', string='Secuencia nombre XML', required=True)

    def active_connect_server(self):
        return self.write({'state': 'active'})

    def inactive_connect_server(self):
        return self.write({'state': 'inactive'})

    def draft_connect_server(self):
        return self.write({'state': 'draft'})
