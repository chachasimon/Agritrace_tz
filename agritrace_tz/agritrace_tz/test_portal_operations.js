const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

function setup(confirm) {
    let submit;
    let request;
    const button = { disabled: false };
    const message = { textContent: "" };
    const form = {
        hidden: true,
        dataset: { assignment: "A1", workDate: "2026-06-01" },
        querySelector: (selector) => selector === "button" ? button : message,
        addEventListener: (_event, handler) => { submit = handler; },
    };
    const code = fs.readFileSync(path.join(__dirname, "../public/js/operations.js"), "utf8");
    vm.runInNewContext(code, {
        frappe: { ready: (callback) => callback(), call: (options) => { request = options; } },
        document: { querySelectorAll: () => [form] },
        window: { confirm },
    });
    return { form, button, message, submit: () => submit({ preventDefault() {} }), request: () => request };
}

test("daily work approval requires confirmation and uses the existing POST workflow", () => {
    const cancelled = setup(() => false);
    cancelled.submit();
    assert.equal(cancelled.request(), undefined);
    assert.equal(cancelled.button.disabled, false);

    const approved = setup(() => true);
    approved.submit();
    const request = approved.request();
    assert.equal(request.method, "agritrace_tz.agritrace_tz.worker_payroll.approve_daily_work_date");
    assert.equal(request.type, "POST");
    assert.equal(request.args.assignment_name, "A1");
    assert.equal(request.args.work_date, "2026-06-01");
    assert.equal(approved.button.disabled, true);
    request.callback({ message: { approved_tasks: 2, attendance: "ATT-1" } });
    assert.match(approved.message.textContent, /Approved 2 task/);
});

test("an unconfirmed approval result tells the user to refresh", () => {
    const approval = setup(() => true);
    approval.submit();
    approval.request().error();
    assert.match(approval.message.textContent, /not confirmed/i);
    assert.match(approval.message.textContent, /refresh/i);
    assert.equal(approval.button.disabled, true);
});

test("unexpected HTTP or network failures do not leave a submitting message", () => {
    const approval = setup(() => true);
    approval.submit();
    approval.request().always();
    assert.match(approval.message.textContent, /not confirmed/i);
    approval.request().callback({ message: { approved_tasks: 1, attendance: "ATT-2" } });
    assert.match(approval.message.textContent, /Approved 1 task/);
});
