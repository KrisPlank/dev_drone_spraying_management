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

from .measurement_units import get_measurement_system

class DroneSprayingDrone(models.Model):
    _name = 'drone.spraying.drone'
    _description = 'Spraying Drone'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string="Drone Name", required=True, tracking=True)
    code = fields.Char(string="Drone Code", required=True, tracking=True)
    manufacturer = fields.Char(string="Manufacturer")
    model = fields.Char(string="Model")
    serial_no = fields.Char(string="Serial Number")
    registration_no = fields.Char(string="Registration Number", tracking=True)
    tank_capacity = fields.Float(string="Tank Capacity", tracking=True)
    tank_capacity_unit = fields.Char(string="Tank Capacity Unit", compute="_compute_measurement_units")
    measurement_system = fields.Selection(
        [('metric', 'Metric'), ('imperial', 'Imperial')],
        compute="_compute_measurement_units",
    )
    status = fields.Selection([
        ('available', 'Available'),
        ('scheduled', 'Scheduled'),
        ('in_operation', 'In Operation'),
        ('maintenance', 'Maintenance'),
        ('out_of_service', 'Out of Service')
    ], string="Status", required=True, default='available', tracking=True)
    purchase_date = fields.Date(string="Purchase Date")
    last_maintenance_date = fields.Date(string="Last Maintenance Date", tracking=True)
    next_maintenance_date = fields.Date(string="Next Maintenance Date", tracking=True)
    next_service_description = fields.Text(string="Next Service Description")
    notes = fields.Text(string="Notes")
    active = fields.Boolean(string="Active", default=True)

    # Warranty Details
    warranty_start_date = fields.Date(string="Warranty Start Date")
    warranty_end_date = fields.Date(string="Warranty End Date")
    warranty_provider = fields.Char(string="Warranty Provider")
    warranty_details = fields.Text(string="Warranty Details/Scope")

    # Document Details
    insurance_policy_no = fields.Char(string="Insurance Policy Number")
    insurance_expiry_date = fields.Date(string="Insurance Expiry Date")
    insurance_doc = fields.Binary(string="Insurance Document")
    insurance_doc_name = fields.Char(string="Insurance Document Name")
    
    flight_permit_no = fields.Char(string="Flight Permit Number")
    permit_expiry_date = fields.Date(string="Permit Expiry Date")
    permit_doc = fields.Binary(string="Flight Permit Document")
    permit_doc_name = fields.Char(string="Permit Document Name")
    
    registration_doc = fields.Binary(string="Registration Certificate")
    registration_doc_name = fields.Char(string="Registration Certificate Name")

    # Flying Hours & Service Tracking
    service_interval_hours = fields.Float(string="Service Interval (Hours)", default=50.0, help="Required flying hours between maintenance/service runs.")
    total_flight_hours = fields.Float(string="Total Flight Hours", compute="_compute_flight_hours", store=True)
    flight_hours_since_service = fields.Float(string="Flight Hours Since Last Service", compute="_compute_flight_hours", store=True)
    hours_until_next_service = fields.Float(string="Hours Until Next Service", compute="_compute_flight_hours", store=True)

    job_ids = fields.One2many('drone.spraying.job', 'drone_id', string="Spraying Jobs")
    job_count = fields.Integer(string="Spraying Jobs Count", compute="_compute_counts")
    maintenance_count = fields.Integer(string="Maintenance Count", compute="_compute_counts")

    def _compute_measurement_units(self):
        system = get_measurement_system(self.env)
        for rec in self:
            rec.measurement_system = system
            rec.tank_capacity_unit = 'L' if system == 'metric' else 'US gal'

    @api.depends('job_ids.flight_hours', 'job_ids.state', 'last_maintenance_date', 'service_interval_hours')
    def _compute_flight_hours(self):
        for rec in self:
            jobs = rec.job_ids.filtered(lambda j: j.state == 'completed')
            total_hours = sum(j.flight_hours for j in jobs)
            rec.total_flight_hours = total_hours
            
            if rec.last_maintenance_date:
                jobs_since_service = jobs.filtered(lambda j: j.end_time and j.end_time.date() > rec.last_maintenance_date)
                since_service_hours = sum(j.flight_hours for j in jobs_since_service)
            else:
                since_service_hours = total_hours
            
            rec.flight_hours_since_service = since_service_hours
            rec.hours_until_next_service = max(0.0, rec.service_interval_hours - since_service_hours)

    def _compute_counts(self):
        for rec in self:
            rec.job_count = len(rec.job_ids)
            rec.maintenance_count = self.env['drone.spraying.maintenance'].search_count([('drone_id', '=', rec.id)])

    def action_view_jobs(self):
        self.ensure_one()
        return {
            'name': 'Spraying Jobs',
            'type': 'ir.actions.act_window',
            'res_model': 'drone.spraying.job',
            'view_mode': 'list,form',
            'domain': [('drone_id', '=', self.id)],
            'context': {'default_drone_id': self.id},
            'target': 'current',
        }

    def action_view_maintenance(self):
        self.ensure_one()
        return {
            'name': 'Maintenance Records',
            'type': 'ir.actions.act_window',
            'res_model': 'drone.spraying.maintenance',
            'view_mode': 'list,form',
            'domain': [('drone_id', '=', self.id)],
            'context': {'default_drone_id': self.id},
            'target': 'current',
        }

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4:
