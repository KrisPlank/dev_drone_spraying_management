# -*- coding: utf-8 -*-
##############################################################################
#
#    OpenERP, Open Source Management Solution
#    Copyright (C) 2015 DevIntelle Consulting Service Pvt.Ltd (<http://www.devintellecs.com>).
#
#    For Module Support : devintelle@gmail.com  or Skype : devintelle
#
##############################################################################

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

from .measurement_units import area_unit_for_system, area_unit_selection, get_measurement_system

class DroneField(models.Model):
    _name = 'drone.field'
    _description = 'Farmer Field'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string="Field Name", required=True, tracking=True)
    farmer_id = fields.Many2one('drone.farmer', string="Farmer", required=True, ondelete='cascade', tracking=True)
    code = fields.Char(string="Field Code", tracking=True)
    area = fields.Float(string="Area", required=True, default=1.0, tracking=True)
    area_unit = fields.Selection(
        selection='_selection_area_unit',
        string="Area Unit",
        required=True,
        default=lambda self: area_unit_for_system(get_measurement_system(self.env)),
        tracking=True,
    )
    area_unit_label = fields.Char(string="Area Unit Label", compute="_compute_area_unit_label")
    crop = fields.Char(string="Crop", tracking=True)
    crop_variety = fields.Char(string="Crop Variety")
    crop_stage = fields.Char(string="Crop Stage")
    village = fields.Char(string="Village")
    address = fields.Text(string="Address")
    latitude = fields.Float(string="GPS Latitude", digits=(10, 7))
    longitude = fields.Float(string="GPS Longitude", digits=(10, 7))
    notes = fields.Text(string="Notes")
    active = fields.Boolean(string="Active", default=True)

    request_count = fields.Integer(string="Service Requests", compute="_compute_request_count")
    job_count = fields.Integer(string="Spraying Jobs", compute="_compute_job_count")

    @api.depends('area_unit')
    def _compute_area_unit_label(self):
        labels = {'acre': 'Acres', 'hectare': 'Hectares'}
        for rec in self:
            rec.area_unit_label = labels.get(rec.area_unit, '')

    @api.model
    def _selection_area_unit(self):
        return area_unit_selection(self.env)

    @api.constrains('area')
    def _check_area(self):
        for rec in self:
            if rec.area <= 0:
                raise ValidationError(_("Field area must be greater than zero."))

    def _compute_request_count(self):
        for rec in self:
            rec.request_count = self.env['drone.spraying.request'].search_count([('field_id', '=', rec.id)])

    def _compute_job_count(self):
        for rec in self:
            rec.job_count = self.env['drone.spraying.job'].search_count([('field_id', '=', rec.id)])

    def action_view_requests(self):
        self.ensure_one()
        return {
            'name': 'Service Requests',
            'type': 'ir.actions.act_window',
            'res_model': 'drone.spraying.request',
            'view_mode': 'list,form',
            'domain': [('field_id', '=', self.id)],
            'context': {'default_farmer_id': self.farmer_id.id, 'default_field_id': self.id},
            'target': 'current',
        }

    def action_view_jobs(self):
        self.ensure_one()
        return {
            'name': 'Spraying Jobs',
            'type': 'ir.actions.act_window',
            'res_model': 'drone.spraying.job',
            'view_mode': 'list,form',
            'domain': [('field_id', '=', self.id)],
            'context': {'default_farmer_id': self.farmer_id.id, 'default_field_id': self.id},
            'target': 'current',
        }

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4:
