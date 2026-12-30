.pragma library

// Pure functions for the Vitals widget: they turn one `sysctl` reading into
// numbers. Nothing here touches QML, so tests/vitals.test.js runs them in node.

// The counters asked of sysctl(8), in one call. `dev.cpu` brings the per-core
// temperatures when coretemp(4) or amdtemp(4) is loaded.
var names = [
  "hw.physmem", "hw.pagesize",
  "vm.stats.vm.v_free_count",
  "kstat.zfs.misc.arcstats.size", "kstat.zfs.misc.arcstats.c_max",
  "kern.cp_time", "vm.loadavg",
  "dev.cpu"
]

function numberOrNull(text) {
  if (text === undefined || text === null || !/^-?[0-9]+(\.[0-9]+)?$/.test(text)) return null
  return Number(text)
}

// "name: value" lines into a reading. Whatever sysctl did not report is null,
// never 0: a machine without ZFS has no ARC, and one without coretemp has no
// temperatures, and neither should read as zero.
function parse(text) {
  var seen = {}
  var temps = []
  var lines = String(text || "").split("\n")
  for (var i = 0; i < lines.length; i++) {
    var at = lines[i].indexOf(": ")
    if (at < 0) continue
    var name = lines[i].slice(0, at)
    var value = lines[i].slice(at + 2).trim()
    var core = /^dev\.cpu\.[0-9]+\.temperature$/.test(name)
    if (core) {
      var degrees = numberOrNull(value.replace(/C$/, ""))
      if (degrees !== null && degrees > -50 && degrees < 150) temps.push(degrees)
    } else {
      seen[name] = value
    }
  }

  var page = numberOrNull(seen["hw.pagesize"])
  var freePages = numberOrNull(seen["vm.stats.vm.v_free_count"])
  var ticks = null
  if (seen["kern.cp_time"] !== undefined) {
    var parts = seen["kern.cp_time"].split(/\s+/).map(numberOrNull)
    if (parts.length === 5 && parts.indexOf(null) < 0) ticks = parts
  }
  var load = null
  if (seen["vm.loadavg"] !== undefined) {
    var loads = seen["vm.loadavg"].replace(/[{}]/g, "").trim().split(/\s+/).map(numberOrNull)
    if (loads.length === 3 && loads.indexOf(null) < 0) load = loads
  }

  return {
    total: numberOrNull(seen["hw.physmem"]),
    free: page !== null && freePages !== null ? page * freePages : null,
    arc: numberOrNull(seen["kstat.zfs.misc.arcstats.size"]),
    arcMax: numberOrNull(seen["kstat.zfs.misc.arcstats.c_max"]),
    ticks: ticks,
    load: load,
    temps: temps
  }
}

// Busy share of the processor between two kern.cp_time readings (user, nice,
// system, interrupt, idle), in percent. Null until there are two readings, and
// when the counters did not move or went backwards.
function busyPercent(before, now) {
  if (!before || !now) return null
  var total = 0
  for (var i = 0; i < 5; i++) {
    var step = now[i] - before[i]
    if (step < 0) return null
    total += step
  }
  if (total <= 0) return null
  return 100 * (total - (now[4] - before[4])) / total
}

function hottest(temps) {
  return temps && temps.length ? Math.max.apply(null, temps) : null
}

function coolest(temps) {
  return temps && temps.length ? Math.min.apply(null, temps) : null
}

// A size as an amount and a binary unit, the way top(1) and zpool(8) count:
// one decimal from a gibibyte up, whole mebibytes below.
function size(bytes) {
  if (bytes === null || bytes === undefined) return null
  var gib = bytes / 1073741824
  if (gib >= 1) return { amount: gib, decimals: 1, unit: "GiB", short: "G" }
  return { amount: Math.round(bytes / 1048576), decimals: 0, unit: "MiB", short: "M" }
}

function share(part, whole) {
  if (part === null || whole === null || part === undefined || !whole) return 0
  return Math.max(0, Math.min(1, part / whole))
}
