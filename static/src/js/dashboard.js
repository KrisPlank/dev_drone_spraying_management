/** @odoo-module **/

import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { rpc } from "@web/core/network/rpc";
import { Component, onWillStart, useState } from "@odoo/owl";

const REQUEST_STATE_LABELS = {
    draft: 'Draft',
    submitted: 'Submitted',
    confirmed: 'Confirmed',
    scheduled: 'Scheduled',
    completed: 'Completed',
    cancelled: 'Cancelled',
    rejected: 'Rejected',
};

const JOB_STATE_LABELS = {
    draft: 'Draft',
    scheduled: 'Scheduled',
    in_progress: 'In Progress',
    completed: 'Completed',
    cancelled: 'Cancelled',
};

const INVOICE_PAYMENT_STATE_LABELS = {
    not_paid: 'Unpaid',
    in_payment: 'In Payment',
    paid: 'Paid',
    partial: 'Partial',
    reversed: 'Reversed',
    invoicing_legacy: 'Legacy',
};

export class DroneSprayingDashboard extends Component {
    setup() {
        this.actionService = useService("action");
        this.state = useState({
            filters: {
                date_preset: 'all_time',
                date_start: '',
                date_end: '',
                farmer_id: 'all'
            },
            stats: {
                request_stats: { draft: 0, submitted: 0, confirmed: 0, scheduled: 0, completed: 0, cancelled: 0, rejected: 0, total: 0 },
                job_stats: { draft: 0, scheduled: 0, in_progress: 0, completed: 0, cancelled: 0, total: 0 },
                invoice_stats: { draft: 0, posted: 0, cancel: 0, paid: 0, total_amount: 0.0 },
                farmers: [],
                recent_requests: [],
                recent_jobs: [],
                recent_invoices: []
            }
        });

        onWillStart(async () => {
            await this.loadStats();
        });
    }

    async loadStats() {
        try {
            const data = await rpc("/drone_spraying/dashboard_stats", {
                filters: this.state.filters
            });
            this.state.stats = data;
        } catch (error) {
            console.error("Failed to load dashboard statistics:", error);
        }
    }

    async onChangeFilter(key, value) {
        this.state.filters[key] = value;
        await this.loadStats();
    }

    async onResetFilters() {
        this.state.filters = {
            date_preset: 'all_time',
            date_start: '',
            date_end: '',
            farmer_id: 'all'
        };
        await this.loadStats();
    }

    viewRecord(model, id) {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            res_model: model,
            res_id: id,
            views: [[false, "form"]],
            target: "current"
        });
    }

    viewList(model, domain = []) {
        let name = 'Customer Invoices';
        if (model === 'drone.spraying.request') {
            name = 'Service Requests';
        } else if (model === 'drone.spraying.job') {
            name = 'Spraying Jobs';
        }
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: name,
            res_model: model,
            domain: domain,
            views: [[false, "list"], [false, "form"]],
            target: "current"
        });
    }

    getRequestStateLabel(state) {
        return REQUEST_STATE_LABELS[state] || state;
    }

    getJobStateLabel(state) {
        return JOB_STATE_LABELS[state] || state;
    }

    getInvoiceStateLabel(inv) {
        if (inv.payment_state === 'paid') return 'Paid';
        if (inv.payment_state === 'in_payment') return 'In Payment';
        if (inv.state === 'posted') return 'Open';
        if (inv.state === 'cancel') return 'Cancelled';
        return 'Draft';
    }

    formatCurrency(amount, currency) {
        const options = currency ? { style: 'currency', currency } : {};
        return (amount || 0).toLocaleString(undefined, options);
    }
}

DroneSprayingDashboard.template = "dev_drone_spraying_management.DroneSprayingDashboard";
registry.category("actions").add("drone_spraying_dashboard", DroneSprayingDashboard);
