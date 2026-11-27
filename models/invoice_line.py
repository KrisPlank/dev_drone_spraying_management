from odoo import api, fields, models


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    is_drone_spraying_service_line = fields.Boolean(
        compute='_compute_is_drone_spraying_service_line',
    )

    @api.depends('product_id')
    def _compute_is_drone_spraying_service_line(self):
        product_ids = self.mapped('product_id').ids
        spraying_product_ids = set(
            self.env['drone.spraying.service'].sudo().search([
                ('product_id', 'in', product_ids),
            ]).mapped('product_id').ids
        )
        for line in self:
            line.is_drone_spraying_service_line = (
                line.product_id.id in spraying_product_ids
            )
