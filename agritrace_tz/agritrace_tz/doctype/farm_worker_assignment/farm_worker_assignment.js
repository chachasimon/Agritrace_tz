// Copyright (c) 2026, aakvatech limited and contributors
// For license information, please see license.txt

// Copyright (c) 2026, aakvatech limited and contributors
// For license information, please see license.txt

frappe.ui.form.on("Farm Worker Assignment", {
    refresh(frm) {
        // Payments are available only for saved, non-cancelled Assignments.
        if (frm.is_new() || frm.doc.status === "Cancelled") {
            return;
        }

        frm.add_custom_button(__("Payments"), function () {
            open_worker_payment_dialog(frm);
        });
    }
});


function open_worker_payment_dialog(frm) {

    // Load completed tasks and available Cash accounts.
    frappe.call({
        method: "agritrace_tz.agritrace_tz.farm_worker_payment.get_worker_payment_details",
        args: {
            assignment_name: frm.doc.name,
            payment_method: "Cash"
        },
        callback: function (r) {

            if (!r.message) {
                return;
            }

            const details = r.message;

            if (!details.tasks || !details.tasks.length) {
                frappe.msgprint(
                    __("There are no completed tasks available for payment.")
                );
                return;
            }

            const dialog = new frappe.ui.Dialog({
                title: __("Worker Payments"),
                size: "large",

                fields: [
                    {
                        fieldtype: "Date",
                        fieldname: "payment_date",
                        label: __("Payment Date"),
                        default: frappe.datetime.get_today(),
                        reqd: 1
                    },
                    {
                        fieldtype: "Select",
                        fieldname: "payment_method",
                        label: __("Payment Method"),
                        options: ["Cash", "Bank"],
                        default: "Cash",
                        reqd: 1
                    },
                    {
                        fieldtype: "Select",
                        fieldname: "payment_account",
                        label: __("Payment Account"),
                        options: details.accounts.map(
                            account => account.name
                        ),
                        reqd: 1
                    },
                    {
                        fieldtype: "HTML",
                        fieldname: "account_notice"
                    },
                    {
                        fieldtype: "Section Break",
                        label: __("Completed Tasks")
                    },
                    {
                        fieldtype: "HTML",
                        fieldname: "task_list"
                    }
                ],

                primary_action_label: __("Submit Payment"),

                primary_action(values) {

                    const allocations = [];
                    let validation_error = false;

                    dialog.fields_dict.task_list.$wrapper
                        .find(".worker-payment-row")
                        .each(function () {

                            const row = $(this);
                            const checkbox = row.find(
                                ".worker-payment-select"
                            );

                            if (!checkbox.is(":checked")) {
                                return;
                            }

                            const amount = flt(
                                row.find(".worker-payment-amount").val()
                            );

                            const outstanding = flt(
                                checkbox.attr("data-outstanding")
                            );

                            const task_row_name = checkbox.attr(
                                "data-task-row"
                            );

                            if (amount <= 0 || amount > outstanding) {
                                frappe.msgprint(
                                    __("Enter a payment greater than zero and not exceeding the outstanding balance.")
                                );

                                validation_error = true;
                                return false;
                            }

                            allocations.push({
                                task_row_name: task_row_name,
                                allocated_amount: amount
                            });
                        });

                    if (validation_error) {
                        return;
                    }

                    if (!allocations.length) {
                        frappe.msgprint(
                            __("Please select at least one task to pay.")
                        );
                        return;
                    }

                    if (!values.payment_account) {
                        frappe.msgprint(
                            __("Please select a payment account.")
                        );
                        return;
                    }

                    frappe.call({
                        method: "agritrace_tz.agritrace_tz.farm_worker_payment.create_worker_payment",

                        args: {
                            assignment_name: frm.doc.name,
                            allocations: JSON.stringify(allocations),
                            payment_date: values.payment_date,
                            payment_method: values.payment_method,
                            payment_account: values.payment_account
                        },

                        freeze: true,
                        freeze_message: __("Processing worker payment..."),

                        callback: function (response) {

                            if (response.message) {
                                dialog.hide();

                                frappe.show_alert({
                                    message: __("Worker payment submitted successfully."),
                                    indicator: "green"
                                });

                                frm.reload_doc();
                            }
                        }
                    });
                }
            });


            // Display the completed task details.
            function render_tasks(tasks) {

                let html = `
                    <div class="table-responsive">
                        <table class="table table-bordered">
                            <thead>
                                <tr>
                                    <th>${__("Select")}</th>
                                    <th>${__("Activity")}</th>
                                    <th>${__("Work Date")}</th>
                                    <th>${__("Quantity")}</th>
                                    <th>${__("Agreed Wages")}</th>
                                    <th>${__("Already Paid")}</th>
                                    <th>${__("Outstanding")}</th>
                                    <th>${__("Pay Amount")}</th>
                                </tr>
                            </thead>
                            <tbody>
                `;

                tasks.forEach(task => {

                    const outstanding = flt(task.outstanding);
                    const disabled = outstanding <= 0 ? "disabled" : "";

                    html += `
                        <tr class="worker-payment-row">
                            <td>
                                <input
                                    type="checkbox"
                                    class="worker-payment-select"
                                    data-task-row="${frappe.utils.escape_html(task.task_row_name)}"
                                    data-outstanding="${outstanding}"
                                    ${disabled}
                                >
                            </td>

                            <td>${frappe.utils.escape_html(task.activity_type || "")}</td>

                            <td>${frappe.utils.escape_html(task.work_date || "")}</td>

                            <td>${flt(task.quantity_worked)}</td>

                            <td>${flt(task.task_wages).toFixed(2)}</td>

                            <td>${flt(task.amount_paid).toFixed(2)}</td>

                            <td>${outstanding.toFixed(2)}</td>

                            <td>
                                <input
                                    type="number"
                                    class="form-control input-sm worker-payment-amount"
                                    min="0"
                                    max="${outstanding}"
                                    step="0.01"
                                    value="${outstanding.toFixed(2)}"
                                    ${disabled}
                                >
                            </td>
                        </tr>
                    `;
                });

                html += `
                            </tbody>
                        </table>
                    </div>

                    <small class="text-muted">
                        ${__("Select one or more completed tasks. You can pay the full amount or make partial payments.")}
                    </small>
                `;
            const totalWages = tasks.reduce(
    (sum, task) => sum + flt(task.task_wages),
    0
);

const totalPaid = tasks.reduce(
    (sum, task) => sum + flt(task.amount_paid),
    0
);

const totalOutstanding = tasks.reduce(
    (sum, task) => sum + flt(task.outstanding),
    0
);

html += `
    <div class="row" style="margin-top: 15px;">
        <div class="col-sm-4">
            <div class="alert alert-info">
                <strong>${__("Total Agreed Wages")}</strong><br>
                ${format_currency(totalWages)}
            </div>
        </div>

        <div class="col-sm-4">
            <div class="alert alert-success">
                <strong>${__("Total Already Paid")}</strong><br>
                ${format_currency(totalPaid)}
            </div>
        </div>

        <div class="col-sm-4">
            <div class="alert alert-warning">
                <strong>${__("Total Outstanding")}</strong><br>
                ${format_currency(totalOutstanding)}
            </div>
        </div>
    </div>
`;    

                dialog.fields_dict.task_list.$wrapper.html(html);
            }


            // Load accounts whenever the payment method changes.
            function load_payment_accounts(payment_method) {

                frappe.call({
                    method: "agritrace_tz.agritrace_tz.farm_worker_payment.get_worker_payment_details",

                    args: {
                        assignment_name: frm.doc.name,
                        payment_method: payment_method
                    },

                    callback: function (response) {

                        if (!response.message) {
                            return;
                        }

                        const accounts = response.message.accounts || [];

                        const account_field =
                            dialog.fields_dict.payment_account;

                        account_field.df.options = accounts
                            .map(account => account.name)
                            .join("\n");

                        account_field.refresh();

                        dialog.set_value(
                            "payment_account",
                            accounts.length ? accounts[0].name : ""
                        );

                        if (!accounts.length) {
                            dialog.fields_dict.account_notice.$wrapper.html(`
                                <div class="alert alert-warning">
                                    ${__("No eligible {0} account is configured for this company.", [payment_method])}
                                </div>
                            `);
                        } else {
                            dialog.fields_dict.account_notice.$wrapper.empty();
                        }
                    }
                });
            }


            // Display tasks and show the dialog.
            render_tasks(details.tasks);

            dialog.show();

            // React to Cash/Bank selection.
            dialog.fields_dict.payment_method.$input.on(
                "change",
                function () {
                    load_payment_accounts(
                        dialog.get_value("payment_method")
                    );
                }
            );

            // Show a notice if no Cash account is available.
            if (!details.accounts.length) {
                dialog.fields_dict.account_notice.$wrapper.html(`
                    <div class="alert alert-warning">
                        ${__("No eligible Cash account is configured for this company.")}
                    </div>
                `);
            }
        }
    });
}