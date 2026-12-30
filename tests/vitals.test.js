// node tests/vitals.test.js: checks Vitals.js against a real sysctl capture.
const fs = require("fs"), path = require("path"), vm = require("vm"), assert = require("assert")
const source = fs.readFileSync(path.join(__dirname, "..", "base/widgets/org.pangeahillsbsd.vitals/contents/code/Vitals.js"), "utf8").replace(/^\.pragma library$/m, "")
const V = {}
vm.runInNewContext(source + "\nObject.assign(out, {names, parse, busyPercent, hottest, coolest, size, share})", { out: V })
const sample = fs.readFileSync(path.join(__dirname, "sysctl.txt"), "utf8")
let passed = 0
function test(name, body) { body(); passed++; console.log("ok   " + name) }

test("a real reading parses", () => {
  const r = V.parse(sample)
  assert.strictEqual(r.total, 68327305216)
  assert.strictEqual(r.free, 4096 * 13830348)
  assert.strictEqual(r.arc, 4774184472)
  assert.strictEqual(r.arcMax, 67253563392)
  assert.deepStrictEqual(Array.from(r.ticks), [171704, 418672, 283432, 16818, 16205854])
  assert.deepStrictEqual(Array.from(r.load), [0.35, 0.28, 0.28])
  assert.strictEqual(r.temps.length, 8)
  assert.strictEqual(V.hottest(r.temps), 34)
  assert.strictEqual(V.coolest(r.temps), 32)
})
test("what sysctl did not report is null, not zero", () => {
  const r = V.parse("hw.physmem: 1000\nhw.pagesize: 4096\n")
  assert.strictEqual(r.free, null)
  assert.strictEqual(r.arc, null)
  assert.strictEqual(r.ticks, null)
  assert.strictEqual(r.load, null)
  assert.strictEqual(r.temps.length, 0)
  assert.strictEqual(V.hottest(r.temps), null)
  const empty = V.parse("")
  assert.strictEqual(empty.total, null)
})
test("garbage values are refused", () => {
  const r = V.parse("hw.physmem: lots\nkern.cp_time: 1 2 3\nvm.loadavg: { a b c }\ndev.cpu.0.temperature: hotC\ndev.cpu.1.temperature: 999.0C\ndev.cpu.0.freq: 3600\n")
  assert.strictEqual(r.total, null)
  assert.strictEqual(r.ticks, null)
  assert.strictEqual(r.load, null)
  assert.strictEqual(r.temps.length, 0)
})
test("busy percent comes from the change between two readings", () => {
  assert.strictEqual(V.busyPercent(null, [1, 1, 1, 1, 1]), null)
  assert.strictEqual(V.busyPercent([0, 0, 0, 0, 0], [10, 0, 10, 5, 75]), 25)
  assert.strictEqual(V.busyPercent([5, 5, 5, 5, 5], [5, 5, 5, 5, 5]), null)       // nothing moved
  assert.strictEqual(V.busyPercent([9, 0, 0, 0, 0], [1, 0, 0, 0, 50]), null)      // counters went backwards
  assert.strictEqual(V.busyPercent([0, 0, 0, 0, 0], [0, 0, 0, 0, 800]), 0)
  assert.strictEqual(V.busyPercent([0, 0, 0, 0, 0], [800, 0, 0, 0, 0]), 100)
})
test("sizes read like top(1)", () => {
  assert.strictEqual(V.size(null), null)
  const big = V.size(4096 * 13830348)
  assert.strictEqual(big.unit, "GiB"); assert.strictEqual(big.amount.toFixed(1), "52.8")
  const small = V.size(373 * 1048576)
  assert.strictEqual(small.unit, "MiB"); assert.strictEqual(small.amount, 373)
})
test("shares stay between 0 and 1", () => {
  assert.strictEqual(V.share(null, 10), 0)
  assert.strictEqual(V.share(5, 0), 0)
  assert.strictEqual(V.share(5, 10), 0.5)
  assert.strictEqual(V.share(50, 10), 1)
})
test("every counter the widget asks for is in the capture", () => {
  for (const name of V.names) assert.ok(sample.includes(name + (name === "dev.cpu" ? "." : ": ")), name)
})
console.log(passed + " passed")
