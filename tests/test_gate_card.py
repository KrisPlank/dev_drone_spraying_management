from datetime import timedelta

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase


class TestGateCard(TransactionCase):
    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param(
            'dev_drone_spraying_management.measurement_system', 'metric',
        )
        self.farmer = self.env['drone.farmer'].create({'name': 'GATE Farmer'})
        self.field = self.env['drone.field'].create({
            'name': 'GATE Field', 'farmer_id': self.farmer.id,
            'area': 1.0, 'area_unit': 'hectare',
        })
        self.tax = self.env['account.tax'].create({
            'name': 'GATE Test Tax', 'type_tax_use': 'sale', 'amount': 7.0,
            'company_id': self.env.company.id,
        })
        product = self.env['product.template'].create({
            'name': 'GATE Test Service', 'type': 'service', 'sale_ok': True,
            'taxes_id': [(6, 0, self.tax.ids)],
        }).product_variant_id
        self.service = self.env['drone.spraying.service'].create({
            'name': 'GATE Service', 'price': 100.0,
            'price_unit': 'fixed', 'product_id': product.id,
        })
        self.request = self.env['drone.spraying.request'].create({
            'farmer_id': self.farmer.id, 'field_id': self.field.id,
            'service_id': self.service.id, 'tax_id': self.tax.id,
            'state': 'submitted',
        })
        self.card = self.env['drone.gate.card'].create({
            'farmer_id': self.farmer.id,
            'expiration_date': self.env['drone.gate.card']._georgia_today() + timedelta(days=30),
            'photo': b'cGhvdG8=',
        })

    def _decision(self, action):
        return self.env['drone.gate.decision'].browse(action['res_id'])

    def _job_for_quote(self):
        self.request.sale_order_id.action_confirm()
        drone = self.env['drone.spraying.drone'].create({
            'name': 'GATE Drone', 'code': 'GATE-DRONE',
        })
        pilot = self.env['drone.spraying.pilot'].create({'name': 'GATE Pilot'})
        return self.env['drone.spraying.job'].create({
            'farmer_id': self.farmer.id, 'field_id': self.field.id,
            'service_id': self.service.id, 'drone_id': drone.id,
            'pilot_id': pilot.id, 'request_id': self.request.id,
            'sale_order_id': self.request.sale_order_id.id,
            'sale_order_line_id': self.request.sale_order_line_id.id,
            'state': 'completed', 'actual_area': 1.0, 'rate': 100.0,
            'extra_charges': 10.0, 'discount': 5.0,
        })

    def test_certification_number_on_verified_card(self):
        self.card.action_verify()
        self.card.certification_number = 'GATE-001'
        self.card.invalidate_recordset(['certification_number'])
        self.assertEqual(self.card.certification_number, 'GATE-001')

    def test_expiry_and_invalidation(self):
        self.card.action_verify()
        self.assertTrue(self.card._is_usable())
        self.card.expiration_date = self.card._georgia_today()
        self.assertFalse(self.card._is_usable())
        decision = self._decision(self.request.action_create_quote())
        self.assertFalse(decision.can_apply)
        self.assertIn('Expired', decision.message)
        self.card._cron_expire_cards()
        self.assertEqual(self.card.state, 'expired')
        self.card.action_invalidate()
        self.assertEqual(self.card.state, 'invalid')

    def test_invalidated_card_cannot_be_applied_from_open_dialog(self):
        self.card.action_verify()
        decision = self._decision(self.request.action_create_quote())
        self.assertTrue(decision.can_apply)
        self.card.action_invalidate()
        with self.assertRaises(ValidationError):
            decision.action_apply()
        self.assertFalse(self.request.sale_order_id)
        decision.action_continue_without()
        self.assertEqual(self.request.sale_order_line_id.tax_ids, self.tax)

    def test_expired_draft_card_is_marked_expired(self):
        self.card.expiration_date = self.card._georgia_today()
        with self.assertRaises(ValidationError):
            self.card.action_verify()
        self.card._cron_expire_cards()
        self.assertEqual(self.card.state, 'expired')

    def test_exempt_quote_and_taxable_invoice(self):
        self.card.action_verify()
        self._decision(self.request.action_create_quote()).action_apply()
        order = self.request.sale_order_id
        self.assertEqual(order.gate_card_id, self.card)
        self.assertFalse(self.request.sale_order_line_id.tax_ids)
        self.assertEqual(order.gate_original_tax_ids, self.tax)
        job = self._job_for_quote()
        self.card.action_invalidate()
        decision = self._decision(job.action_create_invoice())
        self.assertFalse(decision.can_apply)
        decision.action_continue_without()
        self.assertFalse(job.invoice_id.gate_card_id)
        self.assertTrue(job.invoice_id.invoice_line_ids)
        self.assertTrue(all(line.tax_ids == self.tax for line in job.invoice_id.invoice_line_ids))
        self.assertFalse(self.request.sale_order_line_id.tax_ids)

    def test_taxable_quote_and_exempt_invoice(self):
        self.card.action_verify()
        self._decision(self.request.action_create_quote()).action_continue_without()
        self.assertEqual(self.request.sale_order_line_id.tax_ids, self.tax)
        job = self._job_for_quote()
        self._decision(job.action_create_invoice()).action_apply()
        self.assertEqual(job.invoice_id.gate_card_id, self.card)
        self.assertTrue(job.invoice_id.invoice_line_ids)
        self.assertFalse(job.invoice_id.invoice_line_ids.tax_ids)
        self.assertEqual(self.request.sale_order_line_id.tax_ids, self.tax)

    def test_unverified_card_cannot_be_applied(self):
        decision = self._decision(self.request.action_create_quote())
        self.assertFalse(decision.can_apply)
        self.assertFalse(self.request.sale_order_id)
        with self.assertRaises(ValidationError):
            decision.action_apply()