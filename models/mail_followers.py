# -*- coding: utf-8 -*-
##############################################################################
#
#    OpenERP, Open Source Management Solution
#    Copyright (C) 2015 DevIntelle Consulting Service Pvt.Ltd (<http://www.devintellecs.com>).
#
#    For Module Support : devintelle@gmail.com  or Skype : devintelle
#
##############################################################################

from odoo import models, fields, api

class MailFollowers(models.Model):
    _inherit = 'mail.followers'

    res_model_name = fields.Char(
        string='Related Document Model Name',
        compute='_compute_res_model_name',
        store=True
    )

    @api.depends('res_model')
    def _compute_res_model_name(self):
        # Prefetch model names to optimize query performance
        models = self.env['ir.model'].sudo().search([])
        model_names = {model.model: model.name for model in models}
        for rec in self:
            rec.res_model_name = model_names.get(rec.res_model, rec.res_model)

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4:
