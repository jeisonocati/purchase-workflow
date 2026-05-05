# -*- coding: utf-8 -*-

from odoo import api, fields, models, _


class ResCIIU(models.Model):
    _name = "res.ciiu"
    _description = "CIIU"

    name = fields.Char(string="Code and Description")
    code = fields.Char('Code', required=True)
    description = fields.Char('Description', required=True)
    type = fields.Char('Type', store=True, compute="_compute_set_type")
    hasParent = fields.Boolean('Has Parent?')
    parent = fields.Many2one('res.ciiu', 'Parent')
    hasDivision = fields.Boolean('Has Division?')
    division = fields.Many2one('res.ciiu', 'Division')
    hasSection = fields.Boolean('Has Section?')
    section = fields.Many2one('res.ciiu', 'Section')
    hierarchy = fields.Selection([('1', 'Has Parent?'),
                                    ('2', 'Has Division?'),
                                    ('3', 'Has Section?')], string='Hierarchy')

    def name_get(self):
        return [(ciiu.id, '%s - %s' % (ciiu.code, ciiu.description)) for ciiu in self]

    @api.depends('code', 'description')
    def _compute_display_name(self):
        for ciiu in self:
            ciiu.display_name = '%s - %s' % (ciiu.code or '', ciiu.description or '')

    @api.depends('hasParent', 'hasDivision', 'hasSection')
    def _compute_set_type(self):
        for ciiu in self:
            if ciiu.hasParent:
                if ciiu.hasDivision or ciiu.hasSection:
                    ciiu.type = 'view'
                else:
                    ciiu.type = 'other'
            else:
                ciiu.type = 'view'
