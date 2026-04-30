# -*- coding: utf-8 -*-

from odoo import fields, models, api
from odoo.tools.translate import _

DOC_TYPE = [
    ('02', 'Documento electrónico tipo ApplicationResponse'),
    ('04', 'Documento electrónico tipo ApplicationResponse '
           '– Documento Rechazado por la DIAN'),
    ('030', 'Documento electrónico tipo ApplicationResponse '
            '‐ Acuse de recibo de Factura Electrónica de Venta'),
    ('031', 'Documento electrónico tipo ApplicationResponse '
            '‐ Reclamo de la Factura Electrónica de Venta'),
    ('032', 'Documento electrónico tipo ApplicationResponse '
            '‐ Recibo del bien o prestación del servicio'),
    ('033', 'Documento electrónico tipo ApplicationResponse '
            '‐ Aceptación expresa'),
    ('034', 'Documento electrónico tipo ApplicationResponse '
            '‐ Aceptación Tácita')
    ]

# TODO eliminar y pasarlo a los eventos


class ETypeEvent(models.Model):
    _name = 'etype.event'
    _description = 'E-Type Event'
    _order = "code asc"

    name = fields.Char('Name', size=120)
    code = fields.Char('Code', required=True)
    document_type = fields.Selection(DOC_TYPE, string='Events', help='Events')
    code_prefix_file = fields.Char('Document Code Prefix',
                                   help="Nombre del Archivo xml")
    sequence_id = fields.Many2one('ir.sequence', string='Secuencia nombre XML')
