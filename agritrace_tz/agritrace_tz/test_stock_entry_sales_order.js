const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const scripts = JSON.parse(fs.readFileSync(
    path.join(__dirname, "../fixtures/client_script.json"), "utf8"
));

function loadScripts(canCreate = true) {
    const handlers = {};
    let draft;
    const frappe = {
        ui: { form: { on: (doctype, events) => { handlers[doctype] = events; } } },
        model: { can_create: () => canCreate },
        new_doc: (doctype, values, callback) => {
            draft = { doctype, ...values };
            callback(draft);
        },
    };
    for (const script of scripts) {
        vm.runInNewContext(script.script, { frappe, __: (text) => text });
    }
    return { handlers, getDraft: () => draft };
}

test("Sales Order button requires submitted Stock Entry and create permission", () => {
    for (const [status, permitted, expected] of [[0, true, false], [1, false, false], [2, true, false], [1, true, true]]) {
        const { handlers } = loadScripts(permitted);
        let button;
        handlers["Stock Entry"].refresh({
            doc: { docstatus: status },
            add_custom_button: (label, action, group) => { button = { label, action, group }; },
        });
        assert.equal(Boolean(button), expected);
        if (button) {
            assert.equal(button.label, "Sales Order");
            assert.equal(button.group, "Create");
        }
    }
});

test("draft retains prefilled ownership and clears Farm on a later Farmer change", () => {
    const { handlers, getDraft } = loadScripts();
    let createOrder;
    handlers["Stock Entry"].refresh({
        doc: { docstatus: 1, custom_farmer: "Farmer-1", custom_farm: "Farm-1" },
        add_custom_button: (_label, action) => { createOrder = action; },
    });
    createOrder();
    const draft = getDraft();
    assert.equal(draft.doctype, "Sales Order");
    const frm = {
        doc: draft,
        set_value: (field, value) => { draft[field] = value; },
        refresh_field: () => {},
    };
    handlers["Sales Order"].custom_farmer(frm);
    assert.equal(draft.custom_farmer, "Farmer-1");
    assert.equal(draft.custom_farm, "Farm-1");
    draft.custom_farmer = "Farmer-2";
    handlers["Sales Order"].custom_farmer(frm);
    assert.equal(draft.custom_farm, "");
});
