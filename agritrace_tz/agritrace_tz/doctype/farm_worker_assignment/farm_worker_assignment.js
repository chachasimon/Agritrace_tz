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
