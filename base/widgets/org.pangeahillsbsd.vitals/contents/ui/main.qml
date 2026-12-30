// Vitals: free memory, processor load and processor temperature on the panel, and a card on click that
// adds the ZFS cache (ARC), total memory, the load averages and the per-core temperature range.
// First written for Daemonarchy's bar; the arithmetic is in code/Vitals.js.
// FreeBSD only: it reads FreeBSD's counters with one /sbin/sysctl every two seconds.
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.plasma5support as P5Support
import org.kde.kirigami as Kirigami
import "../code/Vitals.js" as Vitals

PlasmoidItem {
    id: root

    // What is shown. Null means sysctl did not report it; that shows as a dash, never as 0.
    property var totalBytes: null
    property var freeBytes: null
    property var arcBytes: null
    property var arcMaxBytes: null
    property var busy: null
    property var load: null
    property var temps: []
    property var lastTicks: null

    readonly property var hottest: Vitals.hottest(temps)
    readonly property bool hot: hottest !== null && hottest >= 90
    readonly property bool warm: hottest !== null && hottest >= 80
    readonly property string dash: "–"
    readonly property string command: "/sbin/sysctl " + Vitals.names.join(" ")

    function take(text) {
        const reading = Vitals.parse(text)
        totalBytes = reading.total
        freeBytes = reading.free
        arcBytes = reading.arc
        arcMaxBytes = reading.arcMax
        load = reading.load
        temps = reading.temps
        // Processor load is the change between two readings, so the first one alone shows nothing:
        // ask again shortly instead of waiting two seconds.
        if (lastTicks === null && reading.ticks !== null) soon.start()
        busy = Vitals.busyPercent(lastTicks, reading.ticks)
        lastTicks = reading.ticks
    }

    function number(value, decimals) { return Number(value).toLocaleString(Qt.locale(), "f", decimals) }
    function sizeText(bytes) {
        const s = Vitals.size(bytes)
        return s ? number(s.amount, s.decimals) + " " + s.unit : dash
    }
    function shortSize(bytes) {
        const s = Vitals.size(bytes)
        return s ? number(s.amount, s.decimals) + s.short : dash
    }
    function percentText(value) { return value === null ? dash : number(Math.round(value), 0) + "%" }
    function degreesText(value, unit) { return value === null ? dash : number(Math.round(value), 0) + unit }

    P5Support.DataSource {
        id: reader
        engine: "executable"
        connectedSources: []
        onNewData: (source, data) => {
            disconnectSource(source)
            root.take(data["stdout"])
        }
    }
    // A monitor has to poll: FreeBSD offers no event for these counters.
    Timer {
        interval: 2000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: if (reader.connectedSources.length === 0) reader.connectSource(root.command)
    }
    Timer {
        id: soon
        interval: 400
        onTriggered: if (reader.connectedSources.length === 0) reader.connectSource(root.command)
    }

    preferredRepresentation: compactRepresentation
    toolTipMainText: "Vitals"
    toolTipSubText: "Free memory · processor load · processor temperature"

    compactRepresentation: MouseArea {
        Layout.minimumWidth: label.implicitWidth + Kirigami.Units.smallSpacing * 2
        Layout.preferredWidth: Layout.minimumWidth
        hoverEnabled: true
        onClicked: root.expanded = !root.expanded

        PlasmaComponents.Label {
            id: label
            anchors.centerIn: parent
            textFormat: Text.PlainText
            text: root.shortSize(root.freeBytes) + " · " + root.percentText(root.busy) + " · " + root.degreesText(root.hottest, "°")
            color: root.hot ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.textColor
        }
    }

    // One reading: a name, its value, a thin bar, and a line of detail.
    component Reading: ColumnLayout {
        id: row
        property string name: ""
        property string value: ""
        property string detail: ""
        property real fill: 0
        property color fillColor: Kirigami.Theme.highlightColor
        Layout.fillWidth: true
        spacing: Kirigami.Units.smallSpacing

        RowLayout {
            Layout.fillWidth: true
            PlasmaComponents.Label { textFormat: Text.PlainText; text: row.name; Layout.fillWidth: true }
            PlasmaComponents.Label { textFormat: Text.PlainText; text: row.value; font.bold: true; font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.2 }
        }
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: Math.max(3, Kirigami.Units.smallSpacing)
            radius: height / 2
            color: Qt.alpha(Kirigami.Theme.textColor, 0.14)
            Rectangle {
                width: Math.round(parent.width * Math.max(0, Math.min(1, row.fill)))
                height: parent.height
                radius: parent.radius
                color: row.fillColor
            }
        }
        PlasmaComponents.Label {
            Layout.fillWidth: true
            textFormat: Text.PlainText
            text: row.detail
            visible: text !== ""
            opacity: 0.7
            font: Kirigami.Theme.smallFont
            elide: Text.ElideRight
        }
    }

    fullRepresentation: ColumnLayout {
        Layout.minimumWidth: Kirigami.Units.gridUnit * 17
        Layout.preferredWidth: Kirigami.Units.gridUnit * 17
        Layout.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.largeSpacing

        Kirigami.Heading { level: 3; text: "Vitals" }
        Reading {
            name: "Free memory"
            value: root.sizeText(root.freeBytes)
            detail: root.totalBytes === null ? "" : "of " + root.sizeText(root.totalBytes)
            fill: Vitals.share(root.freeBytes, root.totalBytes)
        }
        Reading {
            name: "ZFS cache (ARC)"
            value: root.sizeText(root.arcBytes)
            detail: root.arcBytes === null ? "No ZFS on this machine"
                  : root.arcMaxBytes === null ? "" : "may grow to " + root.sizeText(root.arcMaxBytes)
            fill: Vitals.share(root.arcBytes, root.totalBytes)
        }
        Reading {
            name: "Processor"
            value: root.percentText(root.busy)
            detail: root.load === null ? "" : "Load " + root.number(root.load[0], 2) + " · " + root.number(root.load[1], 2) + " · " + root.number(root.load[2], 2)
            fill: root.busy === null ? 0 : root.busy / 100
        }
        Reading {
            name: "Temperature"
            value: root.degreesText(root.hottest, " °C")
            detail: root.hottest === null ? "No sensor (needs coretemp or amdtemp)"
                  : "Cores " + root.number(Math.round(Vitals.coolest(root.temps)), 0) + " to " + root.number(Math.round(root.hottest), 0) + " °C"
            fill: root.hottest === null ? 0 : root.hottest / 100
            fillColor: root.hot ? Kirigami.Theme.negativeTextColor : root.warm ? Kirigami.Theme.neutralTextColor : Kirigami.Theme.highlightColor
        }
        Item { Layout.fillHeight: true }
    }
}
