# -*- coding: utf-8 -*-

from datetime import date
from dateutil.relativedelta import relativedelta

from odoo import models, fields, api, _
from odoo.exceptions import AccessError, ValidationError


class IrSequence(models.Model):
    _inherit = 'ir.sequence'

    use_dian_control = fields.Boolean('Use DIAN resolutions')
    dian_resolution_ids = fields.One2many('ir.sequence.dian_resolution', 'sequence_id', 'DIAN Resolutions')

    @api.model
    def check_active_resolution(self, sequence_id):    
        dian_resolutions_sequences_ids = self.search([('use_dian_control', '=', True),('id', '=', sequence_id)])
        for record in dian_resolutions_sequences_ids:
            if record:
                if len( record.dian_resolution_ids ) > 1:
                    actual_date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    for resolution in record.dian_resolution_ids:
                        if resolution.number_next_actual >= resolution.from_range and resolution.number_next_actual <= resolution.to_range and  actual_date <= resolution.date_to:
                            self.check_active_resolution_cron()
                            return True
        return False

    @api.model
    def check_active_resolution_cron(self):
        dian_resolutions_sequences_ids = self.search([('use_dian_control', '=', True)])
        for record in dian_resolutions_sequences_ids:
            if record:
                if len( record.dian_resolution_ids ) > 1:
                    actual_date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    _active_resolution = False
                    for resolution in record.dian_resolution_ids:
                        if resolution.number_next_actual >= resolution.from_range and resolution.number_next_actual <= resolution.to_range and  actual_date <= resolution.date_to and resolution.active_resolution:
                            continue
                    _active_resolution = False
                    for resolution in record.dian_resolution_ids:
                        if _active_resolution:
                            continue
                        if resolution.number_next_actual >= resolution.from_range and resolution.number_next_actual <= resolution.to_range and  actual_date <= resolution.date_to:
                            record.dian_resolution_ids.write({
                                'active_resolution' : False
                            })
                            resolution.write({
                                    'active_resolution' : True
                            })
                            _active_resolution = True


    def _next(self, sequence_date=None):        
        if not self.use_dian_control:
            return super(IrSequence, self)._next(sequence_date=sequence_date)
        else:
            seq_dian_actual = self.env['ir.sequence.dian_resolution'].search([('sequence_id','=',self.id),('active_resolution','=',True)], limit=1)
            if seq_dian_actual.exists(): 
                print (".......", sequence_date)
                number_actual = seq_dian_actual._next()
                super(IrSequence, self)._next(sequence_date=sequence_date)
                if seq_dian_actual['number_next'] > seq_dian_actual['to_range']:
                    seq_dian_next = self.env['ir.sequence.dian_resolution'].search([('sequence_id','=',self.id),('active_resolution','=',True)], limit=1, offset=1)
                    if seq_dian_next.exists():
                        seq_dian_actual.active_resolution = False
                        return seq_dian_next._next(sequence_date=sequence_date)
                return number_actual
            else:
                raise ValidationError( _('The system needs at least one active DIAN resolution') )


    @api.constrains('dian_resolution_ids')   
    def val_active_resolution(self):  
        _active_resolution = 0
        if self.use_dian_control:
            for record in self.dian_resolution_ids:
                if record.active_resolution:
                    _active_resolution += 1
            if _active_resolution > 1:
                raise ValidationError( _('The system needs only one active DIAN resolution') )
            if _active_resolution == 0:
                raise ValidationError( _('The system needs at least one active DIAN resolution') )