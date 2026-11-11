# -*- coding: utf-8 -*-
##############################################################################
#
#    OpenERP, Open Source Management Solution
#    Copyright (C) 2015 DevIntelle Consulting Service Pvt.Ltd (<http://www.devintellecs.com>).
#
#    For Module Support : devintelle@gmail.com  or Skype : devintelle
#
##############################################################################

import datetime
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class DroneSprayingRequest(models.Model):
    _name = 'drone.spraying.request'
    _description = 'Drone Spraying Request'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char(string="Request Number", readonly=True, default='/', copy=False)
    request_date = fields.Date(string="Request Date", default=fields.Date.today, required=True, tracking=True)
    farmer_id = fields.Many2one('drone.farmer', string="Farmer", required=True, tracking=True)
    field_id = fields.Many2one('drone.field', string="Field", required=True, domain="[('farmer_id', '=', farmer_id)]", tracking=True)
    service_id = fields.Many2one('drone.spraying.service', string="Service", required=True, tracking=True)
    
    crop = fields.Char(string="Crop", tracking=True)
    planned_area = fields.Float(string="Planned Area", tracking=True)
    
    preferred_date = fields.Date(string="Preferred Date", required=True, default=fields.Date.today, tracking=True)
    preferred_time = fields.Selection([
        ('morning', 'Morning'),
        ('afternoon', 'Afternoon'),
        ('evening', 'Evening')
    ], string="Preferred Time", default='morning', required=True, tracking=True)
    priority = fields.Selection([
        ('0', 'Low'),
        ('1', 'Normal'),
        ('2', 'High'),
        ('3', 'Urgent')
    ], string="Priority", default='1', tracking=True)
    notes = fields.Text(string="Notes")
    
    pilot_id = fields.Many2one('drone.spraying.pilot', string="Assigned Pilot", tracking=True)
    drone_id = fields.Many2one('drone.spraying.drone', string="Assigned Drone", tracking=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('confirmed', 'Confirmed'),
        ('scheduled', 'Scheduled'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled')
    ], string="State", default='draft', tracking=True, readonly=True)

    job_count = fields.Integer(string="Jobs", compute="_compute_job_count")

    @api.onchange('farmer_id')
    def _onchange_farmer_id(self):
        if self.farmer_id:
            return {'domain': {'field_id': [('farmer_id', '=', self.farmer_id.id)]}}
        else:
            return {'domain': {'field_id': []}}

    @api.onchange('field_id')
    def _onchange_field_id(self):
        if self.field_id:
            self.crop = self.field_id.crop
            self.planned_area = self.field_id.area

    def _compute_job_count(self):
        for rec in self:
            rec.job_count = self.env['drone.spraying.job'].search_count([('request_id', '=', rec.id)])

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', '/') == '/':
                vals['name'] = self.env['ir.sequence'].next_by_code('drone.spraying.request') or '/'
        return super(DroneSprayingRequest, self).create(vals_list)

    def action_submit(self):
        self.state = 'submitted'

    def action_confirm(self):
        self.state = 'confirmed'

    def action_draft(self):
        self.state = 'draft'

    def action_cancel(self):
        self.state = 'cancelled'

    def action_create_job(self):
        self.ensure_one()
        if not self.drone_id or not self.pilot_id:
            raise ValidationError(_("Please assign a Drone and a Pilot before creating the Spraying Job."))
        
        if self.drone_id.status in ['maintenance', 'out_of_service']:
            raise ValidationError(_("The assigned drone '%s' is in status '%s' and cannot be scheduled.") % (self.drone_id.name, self.drone_id.status))
        if self.pilot_id.status in ['leave', 'inactive']:
            raise ValidationError(_("The assigned pilot '%s' is in status '%s' and cannot be scheduled.") % (self.pilot_id.name, self.pilot_id.status))
        
        # Determine hour based on preference
        hour = 9
        if self.preferred_time == 'afternoon':
            hour = 14
        elif self.preferred_time == 'evening':
            hour = 17
            
        scheduled_datetime = datetime.datetime.combine(self.preferred_date, datetime.time(hour, 0))
        
        # Check overlaps
        self.env['drone.spraying.job']._check_overlap(self.drone_id.id, self.pilot_id.id, scheduled_datetime)

        job_vals = {
            'request_id': self.id,
            'farmer_id': self.farmer_id.id,
            'field_id': self.field_id.id,
            'service_id': self.service_id.id,
            'crop': self.crop or self.field_id.crop,
            'planned_area': self.planned_area or self.field_id.area,
            'rate': self.service_id.price,
            'drone_id': self.drone_id.id,
            'pilot_id': self.pilot_id.id,
            'scheduled_date': scheduled_datetime,
            'state': 'scheduled',
        }
        job = self.env['drone.spraying.job'].create(job_vals)
        self.state = 'scheduled'
        
        # Update drone and pilot status to scheduled
        self.drone_id.status = 'scheduled'
        self.pilot_id.status = 'scheduled'
        
        return {
            'name': 'Spraying Job',
            'type': 'ir.actions.act_window',
            'res_model': 'drone.spraying.job',
            'res_id': job.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def action_view_jobs(self):
        self.ensure_one()
        return {
            'name': 'Spraying Jobs',
            'type': 'ir.actions.act_window',
            'res_model': 'drone.spraying.job',
            'view_mode': 'list,form',
            'domain': [('request_id', '=', self.id)],
            'context': {'default_request_id': self.id},
            'target': 'current',
        }

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4:
