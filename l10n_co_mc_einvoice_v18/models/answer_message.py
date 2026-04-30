# -*- coding: utf-8 -*-

from odoo import api, fields, models, _


class AnswerMessage(models.Model):
    _name = 'answer.message'
    _description = 'Answer Message'

    name = fields.Text('Message', required=True)
    code = fields.Char('Code', required=True)
    description = fields.Text('Description', required=True)
    answer = fields.Char('Answer', required=True)

    def name_get(self):
        return [(answer.id, '%s - %s' % (answer.code, answer.answer)) for answer in self]
