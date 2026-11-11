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

class DroneSprayingMaintenance(models.Model):
    _name = 'drone.spraying.maintenance'
    _description = 'Drone Maintenance'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char(string="Maintenance Number", readonly=True, default='/', copy=False)
    drone_id = fields.Many2one('drone.spraying.drone', string="Drone", required=True, tracking=True)
    maintenance_type = fields.Selection([
        ('routine', 'Routine Service'),
        ('battery', 'Battery Service'),
        ('motor', 'Motor Service'),
        ('propeller', 'Propeller Replacement'),
        ('tank', 'Tank Service'),
        ('repair', 'Repair'),
        ('other', 'Other')
    ], string="Maintenance Type", required=True, default='routine')
    maintenance_date = fields.Date(string="Maintenance Date", default=fields.Date.today, required=True, tracking=True)
    next_maintenance_date = fields.Date(string="Next Maintenance Date", tracking=True)
    description = fields.Text(string="Description")
    cost = fields.Float(string="Cost", tracking=True)
    technician = fields.Char(string="Technician", tracking=True)
    notes = fields.Text(string="Notes")
    state = fields.Selection([
        ('draft', 'Draft'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled')
    ], string="State", default='draft', tracking=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', '/') == '/':
                vals['name'] = self.env['ir.sequence'].next_by_code('drone.spraying.maintenance') or '/'
        return super(DroneSprayingMaintenance, self).create(vals_list)

    def action_start(self):
        for rec in self:
            rec.state = 'in_progress'
            # Repair type is serious → drone goes Out of Service until fixed
            if rec.maintenance_type == 'repair':
                rec.drone_id.status = 'out_of_service'
            else:
                rec.drone_id.status = 'maintenance'

    def action_complete(self):
        for rec in self:
            rec.state = 'completed'
            rec.drone_id.status = 'available'
            rec.drone_id.last_maintenance_date = rec.maintenance_date
            if rec.next_maintenance_date:
                rec.drone_id.next_maintenance_date = rec.next_maintenance_date

    def action_cancel(self):
        for rec in self:
            # If a repair was already in_progress and is now cancelled,
            # the drone is still broken → keep it Out of Service
            if rec.maintenance_type == 'repair' and rec.state == 'in_progress':
                rec.drone_id.status = 'out_of_service'
            else:
                rec.drone_id.status = 'available'
            rec.state = 'cancelled'

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4:
