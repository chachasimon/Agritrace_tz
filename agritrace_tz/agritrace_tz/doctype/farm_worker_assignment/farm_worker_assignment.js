// Copyright (c) 2026, aakvatech limited and contributors
// For license information, please see license.txt

frappe.ui.form.on("Farm Worker Assignment", {
    refresh(frm) {
        if (frm.is_new() || frm.doc.status === "Cancelled") {
            return;
        }

        const worker_name = frm.doc.worker;
        if (!worker_name) {
            return;
        }

        frappe.db.get_value(
            "Farm Worker",
            worker_name,
            "payment_type"
        ).then(({ message }) => {
            if (
                !message ||
                frm.is_new() ||
                frm.doc.status === "Cancelled" ||
                frm.doc.worker !== worker_name
            ) {
                return;
            }

            if (message.payment_type === "Per Task") {
                frm.add_custom_button(
                    __("Generate Draft Purchase Invoice"),
                    () => generate_task_invoice(frm),
                    __("Payments")
                );
            }

            if (
                message.payment_type === "Daily" &&
                frappe.user.has_role("Farmer")
            ) {
                frm.add_custom_button(
                    __("Approve Completed Work for Date"),
                    () => approve_daily_work_date(frm),
                    __("Payments")
                );
            }
        });
    }
});

function approve_daily_work_date(frm) {
    const dialog = new frappe.ui.Dialog({
        title: __("Approve Daily Work"),
        fields: [
            {
                fieldname: "work_date",
                fieldtype: "Date",
                label: __("Work Date"),
                reqd: 1,
                default: frappe.datetime.now_date()
            }
        ],
        primary_action_label: __("Approve Work"),
        primary_action(values) {
            frappe.call({
                method: "agritrace_tz.agritrace_tz.worker_payroll.approve_daily_work_date",
                args: {
                    assignment_name: frm.doc.name,
                    work_date: values.work_date
                },
                freeze: true,
                freeze_message: __("Validating work and recording attendance..."),
                callback(response) {
                    if (!response.message) {
                        return;
                    }

                    dialog.hide();
                    frappe.show_alert({
                        message: __(
                            "{0} completed task(s) approved. Attendance {1} recorded.",
                            [
                                response.message.approved_tasks,
                                response.message.attendance
                            ]
                        ),
                        indicator: "green"
                    });
                    frm.reload_doc();
                }
            });
        }
    });

    dialog.show();
}

function generate_task_invoice(frm) {
    frappe.call({
        method: "agritrace_tz.agritrace_tz.farm_worker_payment.get_task_invoice_details",
        args: { assignment_name: frm.doc.name },
        freeze: true,
        freeze_message: __("Checking approved task balances..."),
        callback(response) {
            if (!response.message) {
                return;
            }

            const details = response.message;
            if (!details.tasks || !details.tasks.length) {
                frappe.msgprint(
                    __("There are no completed, unpaid, un-invoiced tasks for this Assignment.")
                );
                return;
            }

            show_task_invoice_dialog(frm, details);
        }
    });
}

function show_task_invoice_dialog(frm, details) {
    const task_rows = details.tasks.map((task) => `
        <tr>
            <td>
                <input type="checkbox"
                    class="task-invoice-select"
                    data-task-row="${frappe.utils.escape_html(task.task_row_name)}"
                    checked>
            </td>
            <td>${frappe.utils.escape_html(task.activity_type || "")}</td>
            <td>${frappe.utils.escape_html(task.work_date || "")}</td>
            <td>${flt(task.quantity_worked)}</td>
            <td>${format_currency(task.amount_due)}</td>
        </tr>
    `).join("");

    const dialog = new frappe.ui.Dialog({
        title: __("Create Draft Task Purchase Invoice"),
        size: "large",
        fields: [
            {
                fieldtype: "HTML",
                fieldname: "task_summary"
            }
        ],
        primary_action_label: __("Create Draft Invoice"),
        primary_action() {
            const task_row_names = dialog.$wrapper
                .find(".task-invoice-select:checked")
                .map((_, checkbox) => $(checkbox).attr("data-task-row"))
                .get();

            if (!task_row_names.length) {
                frappe.msgprint(__("Select at least one completed task."));
                return;
            }

            frappe.call({
                method: "agritrace_tz.agritrace_tz.farm_worker_payment.generate_task_purchase_invoice",
                args: {
                    assignment_name: frm.doc.name,
                    task_row_names: JSON.stringify(task_row_names)
                },
                freeze: true,
                freeze_message: __("Creating draft Purchase Invoice..."),
                callback(response) {
                    if (!response.message) {
                        return;
                    }

                    dialog.hide();
                    frappe.show_alert({
                        message: __(
                            "Draft Purchase Invoice {0} created for {1}.",
                            [response.message.name, format_currency(response.message.amount)]
                        ),
                        indicator: "green"
                    });
                    frappe.set_route(
                        "Form",
                        "Purchase Invoice",
                        response.message.name
                    );
                }
            });
        }
    });

    dialog.fields_dict.task_summary.$wrapper.html(`
        <p>
            ${__("Worker")}: <strong>${frappe.utils.escape_html(details.worker_name)}</strong><br>
            ${__("Supplier")}: <strong>${frappe.utils.escape_html(details.supplier)}</strong>
        </p>
        <div class="table-responsive">
            <table class="table table-bordered">
                <thead>
                    <tr>
                        <th>${__("Include")}</th>
                        <th>${__("Activity")}</th>
                        <th>${__("Work Date")}</th>
                        <th>${__("Acres")}</th>
                        <th>${__("Unpaid Amount")}</th>
                    </tr>
                </thead>
                <tbody>${task_rows}</tbody>
            </table>
        </div>
        <p class="text-muted">
            ${__("Only completed task rows with an unpaid balance are available. This creates a draft invoice; it does not pay the worker.")}
        </p>
    `);

    dialog.show();
}
