from odoo import fields, models, _
from odoo.exceptions import ValidationError


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    gate_card_id = fields.Many2one('drone.gate.card', string='Applied GATE Card', readonly=True, copy=False, ondelete='restrict')
    gate_original_tax_ids = fields.Many2many('account.tax', string='Taxes Before GATE Exemption', copy=False)


class AccountMove(models.Model):
    _inherit = 'account.move'

    gate_card_id = fields.Many2one('drone.gate.card', string='Applied GATE Card', readonly=True, copy=False, ondelete='restrict')


class DroneGateDecision(models.TransientModel):
    _name = 'drone.gate.decision'
    _description = 'GATE Card Decision'

    request_id = fields.Many2one('drone.spraying.request', readonly=True)
    job_id = fields.Many2one('drone.spraying.job', readonly=True)
    farmer_id = fields.Many2one('drone.farmer', required=True, readonly=True)
    card_id = fields.Many2one('drone.gate.card', readonly=True)
    message = fields.Text(readonly=True)
    can_apply = fields.Boolean(readonly=True)

    def action_apply(self):
        self.ensure_one()
        if not self.card_id or self.card_id.farmer_id != self.farmer_id or not self.card_id._is_usable():
            raise ValidationError(_('This GATE card is no longer verified and current. Return and choose how to proceed.'))
        return self._create_document(self.card_id)

    def action_continue_without(self):
        self.ensure_one()
        return self._create_document(self.env['drone.gate.card'])

    def _create_document(self, card):
        self.ensure_one()
        if bool(self.request_id) == bool(self.job_id):
            raise ValidationError(_('Select exactly one request or job.'))
        record = self.request_id or self.job_id
        if record.farmer_id != self.farmer_id:
            raise ValidationError(_('The farmer has changed. Return and try again.'))
        if self.request_id:
            return self.request_id._create_quote_with_gate(card)
        return self.job_id._create_invoice_with_gate(card)


def gate_decision_action(record, document):
    farmer = record.farmer_id
    cards = farmer.gate_card_ids
    card = cards.filtered(lambda item: item._is_usable())[:1]
    if card:
        message = _('A verified GATE card is available. Apply it to this %s, or continue with tax?') % document
    elif cards:
        latest = cards[:1]
        status = _('Expired') if latest.state in ('draft', 'verified') and latest.expiration_date <= latest._georgia_today() else dict(cards._fields['state'].selection).get(latest.state)
        message = _('No current verified GATE card is available. The latest card is %s. Continue with tax, or return to obtain a valid card.') % status
    else:
        message = _('No GATE card is on file. Continue with tax, or return to obtain a valid card.')
    if document == 'invoice':
        message += '\n' + _('The invoice tax choice may differ from the accepted quotation.')
    wizard = record.env['drone.gate.decision'].create({
        'farmer_id': farmer.id,
        'card_id': card.id,
        'can_apply': bool(card),
        'message': message,
        'request_id' if document == 'quotation' else 'job_id': record.id,
    })
    return {
        'name': _('GATE Card'),
        'type': 'ir.actions.act_window',
        'res_model': 'drone.gate.decision',
        'res_id': wizard.id,
        'view_mode': 'form',
        'target': 'new',
    }