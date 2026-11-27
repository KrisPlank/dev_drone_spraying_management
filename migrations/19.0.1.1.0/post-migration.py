AREA_ACRE_TO_HECTARE = 0.40468564224
PRICE_PER_ACRE_TO_HECTARE = 2.47105381467


def migrate(cr, version):
    cr.execute(
        """
        UPDATE drone_field
           SET area = CASE WHEN area_unit = 'acre' THEN area * %s ELSE area END,
               area_unit = 'hectare'
        """,
        (AREA_ACRE_TO_HECTARE,),
    )
    cr.execute(
        'UPDATE drone_spraying_request SET planned_area = planned_area * %s',
        (AREA_ACRE_TO_HECTARE,),
    )
    cr.execute(
        """
        UPDATE drone_spraying_job
           SET planned_area = planned_area * %s,
               actual_area = actual_area * %s,
               rate = CASE
                   WHEN service.price_unit != 'fixed' THEN rate * %s
                   ELSE rate
               END
          FROM drone_spraying_service AS service
         WHERE drone_spraying_job.service_id = service.id
        """,
        (
            AREA_ACRE_TO_HECTARE,
            AREA_ACRE_TO_HECTARE,
            PRICE_PER_ACRE_TO_HECTARE,
        ),
    )
    cr.execute(
        """
        UPDATE drone_spraying_service
           SET price = price * %s,
               price_unit = 'hectare'
         WHERE price_unit IN ('acre', 'hectare')
        """,
        (PRICE_PER_ACRE_TO_HECTARE,),
    )
    cr.execute(
        """
        WITH linked_lines AS (
            SELECT request.sale_order_line_id AS line_id
              FROM drone_spraying_request AS request
              JOIN drone_spraying_service AS service ON service.id = request.service_id
             WHERE request.sale_order_line_id IS NOT NULL
               AND service.price_unit != 'fixed'
            UNION
            SELECT job.sale_order_line_id AS line_id
              FROM drone_spraying_job AS job
              JOIN drone_spraying_service AS service ON service.id = job.service_id
             WHERE job.sale_order_line_id IS NOT NULL
               AND service.price_unit != 'fixed'
        )
        UPDATE sale_order_line AS line
           SET product_uom_qty = line.product_uom_qty * %s,
               price_unit = line.price_unit * %s
          FROM linked_lines
         WHERE line.id = linked_lines.line_id
           AND COALESCE(line.qty_invoiced, 0) = 0
        """,
        (AREA_ACRE_TO_HECTARE, PRICE_PER_ACRE_TO_HECTARE),
    )
    cr.execute(
        """
        INSERT INTO ir_config_parameter (key, value)
        VALUES ('dev_drone_spraying_management.measurement_system', 'metric')
        ON CONFLICT (key) DO UPDATE SET value = 'metric'
        """
    )
