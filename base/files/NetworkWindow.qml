// The network window: each cable connection, and the choice between an automatic and a fixed address.
// pangeahills-network starts it, writes network.js beside it, and does all the work; this only shows and asks.
import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.plasma.plasma5support as P5Support
import org.kde.kirigami as Kirigami
import "network.js" as Data

Controls.ApplicationWindow {
    id: root

    property var report: ({ports: [], router: "", dns: [], can_undo: false})
    property bool loaded: false
    property bool busy: false
    property string said: ""            // how the last change ended
    property bool saidGood: true

    // Only digits, dots and the like ever reach the command line; the tool checks the meaning.
    readonly property var plain: /^[0-9a-fA-F.:\/]+$/

    function look() { busy = true; runner.connectSource(Data.command + " --status --json") }
    function change(words) { said = ""; busy = true; runner.connectSource(Data.command + " --json " + words) }

    title: "Network"
    width: Kirigami.Units.gridUnit * 34
    height: Kirigami.Units.gridUnit * 30
    minimumWidth: Kirigami.Units.gridUnit * 24
    minimumHeight: Kirigami.Units.gridUnit * 20
    visible: true
    color: Kirigami.Theme.backgroundColor
    Component.onCompleted: look()

    Shortcut { sequence: "Esc"; onActivated: Qt.quit() }
    Shortcut { sequence: "F5"; onActivated: if (!root.busy) root.look() }

    P5Support.DataSource {
        id: runner
        engine: "executable"
        onNewData: (source, data) => {
            disconnectSource(source)
            root.busy = false
            const out = (data["stdout"] || "").trim()
            if (source.indexOf(" --status ") >= 0) {
                try { root.report = JSON.parse(out); root.loaded = true }
                catch (e) { root.said = "This computer's connections could not be read: " + ((data["stderr"] || out).trim() || "no answer"); root.saidGood = false }
                return
            }
            try {
                const end = JSON.parse(out.split("\n").pop())
                root.said = end.summary
                root.saidGood = end.ok
            } catch (e) {
                root.said = "It did not run: " + ((data["stderr"] || out).trim() || "no answer")
                root.saidGood = false
            }
            root.look()
        }
    }

    header: Controls.ToolBar {
        contentItem: RowLayout {
            Controls.Label {
                Layout.fillWidth: true
                Layout.margins: Kirigami.Units.smallSpacing
                wrapMode: Text.WordWrap
                text: root.said ? root.said
                    : root.busy && !root.loaded ? "Looking…"
                    : root.busy ? "Working… this can take half a minute."
                    : "A change asks for your password and is put on at once."
                color: root.said && !root.saidGood ? Kirigami.Theme.negativeTextColor
                     : root.said ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.textColor
            }
            Controls.BusyIndicator {
                running: root.busy
                visible: running
                implicitHeight: Kirigami.Units.iconSizes.medium
                implicitWidth: implicitHeight
            }
        }
    }

    footer: Controls.ToolBar {
        contentItem: RowLayout {
            Controls.Label {
                Layout.fillWidth: true
                Layout.margins: Kirigami.Units.smallSpacing
                elide: Text.ElideRight
                opacity: 0.8
                text: !root.loaded ? "" : "Router: " + (root.report.router || "none") + "      Name servers: " + (root.report.dns.join(", ") || "none")
            }
            Controls.Button {
                visible: root.report.can_undo
                enabled: !root.busy
                icon.name: "edit-undo"
                text: "Put back"
                Controls.ToolTip.text: "The setting from before the last change"
                Controls.ToolTip.visible: hovered
                onClicked: root.change("--undo")
            }
            Controls.Button {
                enabled: !root.busy
                icon.name: "view-refresh"
                text: "Look again"
                onClicked: { root.said = ""; root.look() }
            }
        }
    }

    Controls.ScrollView {
        anchors.fill: parent
        contentWidth: availableWidth

        ColumnLayout {
            width: parent.width
            spacing: Kirigami.Units.largeSpacing

            Kirigami.PlaceholderMessage {
                Layout.fillWidth: true
                Layout.topMargin: Kirigami.Units.gridUnit * 4
                visible: root.loaded && root.report.ports.length === 0
                icon.name: "network-wired-unavailable"
                text: "No cable connection was found in this computer"
                explanation: "Wi-Fi is not set up from here yet."
            }

            Repeater {
                model: root.report.ports

                Kirigami.AbstractCard {
                    id: card
                    required property var modelData
                    readonly property var port: modelData
                    readonly property bool byHand: port.mode === "other"
                    property bool fixed: port.mode === "fixed"
                    // What the fields start with: the fixed setting, or else what the connection has now, so that
                    // "keep the address I have" is one click.
                    readonly property string dnsNow: (port.dns.length ? port.dns : root.report.dns).join(", ")
                    readonly property bool complete: [address.text, mask.text, router.text].every(t => root.plain.test(t))
                        && dns.text.trim() !== "" && dns.text.split(/[,\s]+/).every(t => t === "" || root.plain.test(t))
                    readonly property bool changed: fixed !== (port.mode === "fixed") || port.mode === "none"
                        || (fixed && (address.text !== port.address || mask.text !== port.mask || router.text !== (port.set_router || port.router) || dns.text !== dnsNow))

                    Layout.fillWidth: true
                    Layout.margins: Kirigami.Units.largeSpacing

                    contentItem: ColumnLayout {
                        spacing: Kirigami.Units.smallSpacing

                        RowLayout {
                            spacing: Kirigami.Units.largeSpacing
                            Kirigami.Icon {
                                source: card.port.address ? "network-wired-activated" : card.port.link ? "network-wired" : "network-wired-unavailable"
                                implicitWidth: Kirigami.Units.iconSizes.large
                                implicitHeight: implicitWidth
                            }
                            ColumnLayout {
                                spacing: 0
                                Kirigami.Heading {
                                    level: 3
                                    text: "Cable connection" + (root.report.ports.length > 1 ? " " + card.port.name : "")
                                }
                                Controls.Label {
                                    text: card.port.address ? "Connected, address " + card.port.address
                                        : card.port.link ? "Cable plugged in, but no address" : "No cable plugged in"
                                    color: card.port.address ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.neutralTextColor
                                }
                                Controls.Label {
                                    Layout.fillWidth: true
                                    elide: Text.ElideRight
                                    opacity: 0.7
                                    font: Kirigami.Theme.smallFont
                                    text: (card.port.about ? card.port.about + "  ·  " : "") + card.port.name
                                }
                            }
                        }

                        Kirigami.InlineMessage {
                            Layout.fillWidth: true
                            visible: card.byHand
                            type: Kirigami.MessageType.Information
                            text: "This connection was set by hand in /etc/rc.conf in a way this window does not read (" + card.port.extras.join(" ") + "). It is left alone."
                        }

                        Controls.RadioButton {
                            id: auto
                            enabled: !card.byHand && !root.busy
                            checked: !card.fixed
                            text: "Automatic: the router gives this computer its address (recommended)"
                            onToggled: card.fixed = !checked
                        }
                        Controls.RadioButton {
                            enabled: !card.byHand && !root.busy
                            checked: card.fixed
                            text: "Fixed address: always the same one"
                            onToggled: card.fixed = checked
                        }

                        Kirigami.FormLayout {
                            Layout.fillWidth: true
                            visible: card.fixed
                            enabled: !root.busy

                            Controls.TextField {
                                id: address
                                Kirigami.FormData.label: "Address:"
                                text: card.port.address
                                placeholderText: "192.168.1.50"
                            }
                            Controls.TextField {
                                id: mask
                                Kirigami.FormData.label: "Subnet mask:"
                                text: card.port.mask || "255.255.255.0"
                                placeholderText: "255.255.255.0"
                            }
                            Controls.TextField {
                                id: router
                                Kirigami.FormData.label: "Router:"
                                text: card.port.set_router || card.port.router || root.report.router
                                placeholderText: "192.168.1.1"
                            }
                            Controls.TextField {
                                id: dns
                                Kirigami.FormData.label: "Name servers (DNS):"
                                text: card.dnsNow
                                placeholderText: "192.168.1.1"
                            }
                            Controls.Label {
                                opacity: 0.7
                                font: Kirigami.Theme.smallFont
                                text: "The fields start with what this connection has now. Pick an address your router does not hand out to others."
                                wrapMode: Text.WordWrap
                                Layout.maximumWidth: Kirigami.Units.gridUnit * 22
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            Item { Layout.fillWidth: true }
                            Controls.Button {
                                icon.name: "dialog-ok-apply"
                                text: "Apply"
                                enabled: !root.busy && !card.byHand && card.changed && (!card.fixed || card.complete)
                                onClicked: root.change("--set " + card.port.name + (card.fixed
                                    ? " " + address.text + " " + mask.text + " " + router.text + " " + dns.text.trim().split(/[,\s]+/).filter(t => t).join(",")
                                    : " auto"))
                            }
                        }
                    }
                }
            }
        }
    }
}
