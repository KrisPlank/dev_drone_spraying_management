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
from datetime import date

class DroneSprayingPilot(models.Model):
    _name = 'drone.spraying.pilot'
    _description = 'Spraying Pilot'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string="Pilot Name", required=True, tracking=True)
    employee_id = fields.Many2one('hr.employee', string="Employee", tracking=True)
    mobile = fields.Char(string="Mobile", tracking=True)
    email = fields.Char(string="Email", tracking=True)
    certification_number = fields.Char(string="Certification Number", tracking=True)
    certification_expiry = fields.Date(string="Certification Expiry Date", tracking=True)
    experience = fields.Char(string="Experience", help="Years of experience or description")
    status = fields.Selection([
        ('available', 'Available'),
        ('scheduled', 'Scheduled'),
        ('on_duty', 'On Duty'),
        ('leave', 'Leave'),
        ('inactive', 'Inactive')
    ], string="Status", required=True, default='available', tracking=True)
    notes = fields.Text(string="Notes")
    active = fields.Boolean(string="Active", default=True)

    certification_status = fields.Selection([
        ('valid', 'Valid'),
        ('expiring_soon', 'Expiring Soon (30 Days)'),
        ('expired', 'Expired')
    ], string="Certification Status", compute="_compute_certification_status", store=True)

    @api.depends('certification_expiry')
    def _compute_certification_status(self):
        today = date.today()
        for rec in self:
            if not rec.certification_expiry:
                rec.certification_status = 'valid'
                continue
            delta = (rec.certification_expiry - today).days
            if delta < 0:
                rec.certification_status = 'expired'
            elif delta <= 30:
                rec.certification_status = 'expiring_soon'
            else:
                rec.certification_status = 'valid'

    def write(self, vals):
        res = super(DroneSprayingPilot, self).write(vals)
        # Auto-set pilot Inactive when certification becomes expired
        if 'certification_expiry' in vals or 'certification_status' in vals:
            for rec in self:
                if rec.certification_status == 'expired' and rec.status not in ('inactive', 'leave'):
                    rec.status = 'inactive'
        return res

    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        if self.employee_id:
            self.name = self.employee_id.name
            self.mobile = self.employee_id.work_phone or self.employee_id.mobile_phone
            self.email = self.employee_id.work_email

    def action_set_leave(self):
        """Manually put pilot on Leave (e.g. annual leave, sick leave)."""
        for rec in self:
            rec.status = 'leave'

    def action_return_from_leave(self):
        """Bring pilot back from Leave to Available."""
        for rec in self:
            rec.status = 'available'

    def action_set_inactive(self):
        """Manually mark pilot as Inactive (e.g. resigned, long-term unavailable)."""
        for rec in self:
            rec.status = 'inactive'

    def action_reactivate(self):
        """Reactivate an inactive pilot back to Available."""
        for rec in self:
            rec.status = 'available'

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4: