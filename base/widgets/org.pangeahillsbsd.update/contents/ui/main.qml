// The update button: a dot when updates are waiting, and a card that says what they are and starts them.
// pangeahills-update does the work; this only shows what it found. It looks once a day, without a password.
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.plasma5support as P5Support
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root

    readonly property string tool: "/usr/local/bin/pangeahills-update updates"
    property var state: ({ count: null, checked: 0, download: "", error: "", restart_after: false, due: false, notable: [], layer: "" })
    property bool checking: false
    // layer: PangeaHillsBSD's Linux layer, kernel modules that fit one kernel only (linux-sandbox/). "build": FreeBSD's kernel is
    // another than they were built for, and the update builds them again; "restart": built, and in use after the next start.
    readonly property bool layerWaits: state.layer === "build"
    readonly property bool waiting: (state.count !== null && state.count > 0) || layerWaits

    readonly property string headline: checking ? "Looking for updates…"
        : state.count === null ? (state.error ? "Could not look for updates" : "Not checked yet")
        : state.count === 0 ? (layerWaits ? "The browser sandbox needs an update" : "Up to date")
        : state.count === 1 ? "1 update waiting" : state.count + " updates waiting"

    function look() {
        if (checking) return
        checking = true
        runner.connectSource(tool + " --check")
    }

    P5Support.DataSource {
        id: runner
        engine: "executable"
        onNewData: (source, data) => {
            disconnectSource(source)
            if (source.startsWith("konsole ")) { reread.restart(); return }
            if (source.endsWith("--check")) root.checking = false
            let answer = null
            try { answer = JSON.parse(data["stdout"]) } catch (e) { }
            if (answer === null) {
                root.state = Object.assign({}, root.state, { error: data["exit code"] === 127
                    ? "The update tool is not installed" : "The update tool did not answer" })
                return
            }
            root.state = answer
            if (answer.due && source === root.tool) root.look()
        }
    }
    // Reads a small file; the tool itself decides whether a day has passed and a new look is due.
    Timer {
        id: reread
        interval: 15 * 60 * 1000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: if (!root.checking) runner.connectSource(root.tool)
    }

    preferredRepresentation: compactRepresentation
    toolTipMainText: "Updates"
    toolTipSubText: headline

    compactRepresentation: MouseArea {
        Layout.minimumWidth: Kirigami.Units.iconSizes.small + Kirigami.Units.smallSpacing * 2
        hoverEnabled: true
        onClicked: root.expanded = !root.expanded
        Accessible.name: "Updates: " + root.headline
        Accessible.role: Accessible.Button

        Kirigami.Icon {
            id: icon
            anchors.centerIn: parent
            width: Math.min(parent.width, parent.height, Kirigami.Units.iconSizes.smallMedium)
            height: width
            source: "system-software-update"
            opacity: root.waiting ? 1 : 0.6
        }
        Rectangle {
            visible: root.waiting
            anchors { right: icon.right; bottom: icon.bottom }
            width: Math.round(icon.width * 0.4)
            height: width
            radius: width / 2
            color: Kirigami.Theme.highlightColor
            border.color: Kirigami.Theme.backgroundColor
        }
    }

    fullRepresentation: ColumnLayout {
        Layout.minimumWidth: Kirigami.Units.gridUnit * 18
        Layout.preferredWidth: Kirigami.Units.gridUnit * 18
        spacing: Kirigami.Units.largeSpacing

        component Line: PlasmaComponents.Label {
            Layout.fillWidth: true
            textFormat: Text.PlainText
            wrapMode: Text.WordWrap
            visible: text !== ""
        }

        Kirigami.Heading { level: 3; text: root.headline; Layout.fillWidth: true; wrapMode: Text.WordWrap }
        Line { text: root.state.count > 0 && root.state.download ? root.state.download + " to download" : "" }
        Line { text: root.state.notable.join("\n") }
        Line {
            text: root.waiting && root.state.restart_after ? "FreeBSD itself is part of this update: restart the computer afterwards." : ""
        }
        Line {
            text: root.layerWaits ? "The Linux layer for the browser's own sandbox is for another kernel than this computer's. Update… builds it again; until then the browser runs in its room without its own sandbox after a restart."
                : root.state.layer === "restart" ? "Restart the computer: the Linux layer for the browser's own sandbox was built for its kernel and comes with the next start." : ""
        }
        Line { text: root.state.error; color: Kirigami.Theme.negativeTextColor }
        Line {
            text: root.state.checked ? "Checked " + new Date(root.state.checked * 1000).toLocaleString(Qt.locale(), Locale.ShortFormat) : ""
            opacity: 0.7
            font: Kirigami.Theme.smallFont
        }
        RowLayout {
            Layout.fillWidth: true
            PlasmaComponents.Button {
                text: "Check now"
                icon.name: "view-refresh"
                enabled: !root.checking
                onClicked: root.look()
            }
            Item { Layout.fillWidth: true }
            PlasmaComponents.Button {
                text: "Update…"
                icon.name: "system-software-update"
                enabled: root.waiting && !root.checking
                onClicked: { root.expanded = false; runner.connectSource("konsole -e /usr/local/bin/pangeahills-update --wait") }
            }
        }
        Line { text: "A snapshot of the system is made before every update."; opacity: 0.7; font: Kirigami.Theme.smallFont }
        Item { Layout.fillHeight: true }
    }
}
