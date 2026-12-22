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

class DroneFarmer(models.Model):
    _name = 'drone.farmer'
    _description = 'Drone Farmer'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    code = fields.Char(string="Farmer Code", readonly=True, default='/', copy=False)
    name = fields.Char(string="Farmer Name", required=True, tracking=True)
    mobile = fields.Char(string="Mobile", tracking=True)
    email = fields.Char(string="Email", tracking=True)
    street = fields.Char(string="Address")
    village = fields.Char(string="Village", tracking=True)
    city = fields.Char(string="City")
    state_id = fields.Many2one('res.country.state', string="State")
    zip = fields.Char(string="Pincode")
    notes = fields.Text(string="Notes")
    active = fields.Boolean(string="Active", default=True)
    partner_id = fields.Many2one('res.partner', string="Linked Contact", ondelete='restrict', tracking=True)
    field_ids = fields.One2many('drone.field', 'farmer_id', string="Fields")
    gate_card_ids = fields.One2many('drone.gate.card', 'farmer_id', string="GATE Cards")
    field_count = fields.Integer(string="Field Count", compute="_compute_field_count")

    @api.depends('field_ids')
    def _compute_field_count(self):
        for rec in self:
            rec.field_count = len(rec.field_ids)

    def action_view_fields(self):
        self.ensure_one()
        return {
            'name': 'Fields',
            'type': 'ir.actions.act_window',
            'res_model': 'drone.field',
            'view_mode': 'list,form',
            'domain': [('farmer_id', '=', self.id)],
            'context': {'default_farmer_id': self.id},
            'target': 'current',
        }

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('code', '/') == '/':
                vals['code'] = self.env['ir.sequence'].next_by_code('drone.farmer') or '/'
            if not vals.get('partner_id') and vals.get('name'):
                partner = self.env['res.partner'].create({
                    'name': vals.get('name'),
                    'phone': vals.get('mobile'),
                    'email': vals.get('email'),
                    'street': vals.get('street'),
                    'city': vals.get('city'),
                    'state_id': vals.get('state_id'),
                    'zip': vals.get('zip'),
                    'comment': vals.get('notes'),
                })
                vals['partner_id'] = partner.id
        return super(DroneFarmer, self).create(vals_list)

    def write(self, vals):
        res = super(DroneFarmer, self).write(vals)
        for rec in self:
            if rec.partner_id:
                partner_vals = {}
                if 'name' in vals:
                    partner_vals['name'] = vals['name']
                if 'mobile' in vals:
                    partner_vals['phone'] = vals['mobile']
                if 'email' in vals:
                    partner_vals['email'] = vals['email']
                if 'street' in vals:
                    partner_vals['street'] = vals['street']
                if 'city' in vals:
                    partner_vals['city'] = vals['city']
                if 'state_id' in vals:
                    partner_vals['state_id'] = vals['state_id']
                if 'zip' in vals:
                    partner_vals['zip'] = vals['zip']
                if partner_vals:
                    rec.partner_id.write(partner_vals)
        return res

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4:
