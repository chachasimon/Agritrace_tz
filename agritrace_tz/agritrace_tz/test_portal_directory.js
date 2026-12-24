const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

function createDirectory(singular, plural, records, filterNames) {
    const controls = { hidden: true };
    const count = {};
    const noResults = {};
    const search = input();
    const filters = filterNames.map((name) => ({ ...input(), dataset: { directoryFilter: name } }));
    const cards = records.map((record) => ({
        textContent: record.text,
        hidden: false,
        getAttribute: (name) => record[name],
    }));
    const directory = {
        dataset: { directorySingular: singular, directoryPlural: plural },
        querySelector: (selector) => ({
            "[data-directory-controls]": controls,
            "[data-directory-search]": search,
            "[data-directory-count]": count,
            "[data-directory-no-results]": noResults,
        })[selector],
        querySelectorAll: (selector) => selector === "[data-directory-filter]" ? filters : cards,
    };
    return { directory, controls, search, filters, cards, count, noResults };
}

function input() {
    return {
        value: "",
        handlers: {},
        addEventListener(event, handler) { this.handlers[event] = handler; },
    };
}

function loadDirectories(...directories) {
    const script = fs.readFileSync(path.join(__dirname, "../public/js/directory-filters.js"), "utf8");
    vm.runInNewContext(script, {
        frappe: { ready: (callback) => callback() },
        document: { querySelectorAll: () => directories.map((item) => item.directory) },
    });
}

test("crop cycles combine search, farm and status filters", () => {
    const cycles = createDirectory("crop cycle", "crop cycles", [
        { text: "Maize Farm A", "data-filter-farm": "Farm A", "data-filter-status": "Growing" },
        { text: "Rice Farm B", "data-filter-farm": "Farm B", "data-filter-status": "Planned" },
    ], ["farm", "status"]);
    loadDirectories(cycles);
    assert.equal(cycles.controls.hidden, false);
    cycles.search.value = "maize";
    cycles.search.handlers.input();
    assert.deepEqual(cycles.cards.map((card) => card.hidden), [false, true]);
    assert.equal(cycles.count.textContent, "1 crop cycle");
    cycles.filters[0].value = "Farm B";
    cycles.filters[0].handlers.change();
    assert.equal(cycles.noResults.hidden, false);
    assert.equal(cycles.count.textContent, "0 crop cycles");
    cycles.search.value = "";
    cycles.search.handlers.input();
    cycles.filters[1].value = "Planned";
    cycles.filters[1].handlers.change();
    assert.deepEqual(cycles.cards.map((card) => card.hidden), [true, false]);
    assert.equal(cycles.noResults.hidden, true);
});

test("My Farms retains status filtering and counts", () => {
    const farms = createDirectory("farm", "farms", [
        { text: "North Farm", "data-filter-status": "Active" },
        { text: "South Farm", "data-filter-status": "Inactive" },
    ], ["status"]);
    loadDirectories(farms);
    farms.filters[0].value = "Active";
    farms.filters[0].handlers.change();
    assert.deepEqual(farms.cards.map((card) => card.hidden), [false, true]);
    assert.equal(farms.count.textContent, "1 farm");
    farms.filters[0].value = "";
    farms.filters[0].handlers.change();
    assert.equal(farms.count.textContent, "2 farms");
});

test("financial records combine farm, type and search filters", () => {
    const records = createDirectory("record", "records", [
        { text: "Crop Sales Farm A", "data-filter-farm": "Farm A", "data-filter-type": "Income" },
        { text: "Seeds Farm A", "data-filter-farm": "Farm A", "data-filter-type": "Expense" },
        { text: "Seeds Farm B", "data-filter-farm": "Farm B", "data-filter-type": "Expense" },
    ], ["farm", "type"]);
    loadDirectories(records);
    records.search.value = "seeds";
    records.search.handlers.input();
    records.filters[0].value = "Farm A";
    records.filters[0].handlers.change();
    records.filters[1].value = "Expense";
    records.filters[1].handlers.change();
    assert.deepEqual(records.cards.map((card) => card.hidden), [true, false, true]);
    assert.equal(records.count.textContent, "1 record");
    records.filters[1].value = "Income";
    records.filters[1].handlers.change();
    assert.equal(records.noResults.hidden, false);
    assert.equal(records.count.textContent, "0 records");
});

test("inventory search and farm filters work together", () => {
    const stock = createDirectory("stock record", "stock records", [
        { text: "Maize Seed Store A", "data-filter-farm": "Farm A" },
        { text: "Maize Seed Store B", "data-filter-farm": "Farm B" },
        { text: "Fertilizer Store A", "data-filter-farm": "Farm A" },
    ], ["farm"]);
    loadDirectories(stock);
    stock.search.value = "maize";
    stock.search.handlers.input();
    stock.filters[0].value = "Farm A";
    stock.filters[0].handlers.change();
    assert.deepEqual(stock.cards.map((card) => card.hidden), [false, true, true]);
    assert.equal(stock.count.textContent, "1 stock record");
    stock.search.value = "rice";
    stock.search.handlers.input();
    assert.equal(stock.noResults.hidden, false);
});
