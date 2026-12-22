from datetime import datetime
from zoneinfo import ZoneInfo

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class DroneGateCard(models.Model):
    _name = 'drone.gate.card'
    _description = 'Farmer GATE Card'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'
    _rec_name = 'farmer_id'

    farmer_id = fields.Many2one('drone.farmer', required=True, ondelete='cascade', tracking=True)
    certification_number = fields.Char(string='Certification Number', tracking=True)
    expiration_date = fields.Date(
        required=True, tracking=True,
        help='The card expires at the start of this date in Georgia local time.',
    )
    photo = fields.Binary(string='Card Photo', attachment=True, required=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('verified', 'Verified'),
        ('invalid', 'Invalid'),
        ('expired', 'Expired'),
    ], default='draft', required=True, readonly=True, tracking=True, copy=False)

    def action_verify(self):
        for card in self:
            if card.state != 'draft':
                raise ValidationError(_('Only a draft GATE card can be verified.'))
            if not card.photo or not card.expiration_date or card.expiration_date <= card._georgia_today():
                raise ValidationError(_('A card photo and a future expiration date are required to verify a GATE card.'))
            card.state = 'verified'

    def action_invalidate(self):
        self.write({'state': 'invalid'})

    @api.model
    def _georgia_today(self):
        return datetime.now(ZoneInfo('America/New_York')).date()

    @api.model
    def _cron_expire_cards(self):
        self.search([
            ('state', 'in', ('draft', 'verified')),
            ('expiration_date', '<=', self._georgia_today()),
        ]).write({'state': 'expired'})

    def _is_usable(self):
        self.ensure_one()
        return bool(self.state == 'verified' and self.photo and self.expiration_date and self.expiration_date > self._georgia_today())