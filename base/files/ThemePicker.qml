// The theme picker: one card per theme, its wallpaper with a small desktop drawn in the theme's colours.
// pangeahills-theme starts it and writes themes.js beside it.
import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.plasma.plasma5support as P5Support
import org.kde.kirigami as Kirigami
import "themes.js" as Data

Controls.ApplicationWindow {
    id: root

    property string busy: ""        // the theme being put on
    property string problem: ""
    property string current: {
        const on = Data.themes.find(t => t.current)
        return on ? on.name : ""
    }

    function choose(theme) {
        if (busy) return
        problem = ""
        busy = theme.name
        runner.connectSource(Data.command + theme.name)
    }

    title: "PangeaHillsBSD Themes"
    width: Kirigami.Units.gridUnit * 50
    height: Kirigami.Units.gridUnit * 36
    minimumWidth: Kirigami.Units.gridUnit * 18
    minimumHeight: Kirigami.Units.gridUnit * 16
    visible: true
    color: Kirigami.Theme.backgroundColor

    P5Support.DataSource {
        id: runner
        engine: "executable"
        onNewData: (source, data) => {
            disconnectSource(source)
            if (data["exit code"] === 0) root.current = root.busy
            else root.problem = (data["stderr"] || "exit " + data["exit code"]).trim()
            root.busy = ""
        }
    }

    header: Controls.ToolBar {
        contentItem: RowLayout {
            Controls.Label {
                Layout.fillWidth: true
                Layout.margins: Kirigami.Units.smallSpacing
                elide: Text.ElideRight
                text: root.problem ? root.problem
                    : root.busy ? "Switching…"
                    : "Colours, wallpaper, lock screen and Konsole change together. Open terminals keep their colours."
                color: root.problem ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.textColor
            }
            Controls.BusyIndicator {
                running: root.busy !== ""
                visible: running
                implicitHeight: Kirigami.Units.iconSizes.medium
                implicitWidth: implicitHeight
            }
        }
    }

    Controls.ScrollView {
        id: view
        anchors.fill: parent
        contentWidth: availableWidth

        GridView {
            id: grid
            readonly property int columns: Math.max(1, Math.floor(width / (Kirigami.Units.gridUnit * 12)))
            anchors.fill: parent
            anchors.margins: Kirigami.Units.largeSpacing
            cellWidth: Math.floor(width / columns)
            cellHeight: Math.round(cellWidth * 0.62) + Kirigami.Units.gridUnit * 2
            model: Data.themes
            focus: true
            keyNavigationEnabled: true
            currentIndex: Data.themes.findIndex(t => t.name === root.current)
            Keys.onReturnPressed: if (currentIndex >= 0) root.choose(Data.themes[currentIndex])
            Keys.onSpacePressed: if (currentIndex >= 0) root.choose(Data.themes[currentIndex])
            Keys.onEscapePressed: Qt.quit()

            delegate: Controls.ItemDelegate {
                id: card
                required property var modelData
                required property int index
                readonly property var c: modelData.colors
                readonly property bool on: modelData.name === root.current

                width: grid.cellWidth
                height: grid.cellHeight
                padding: Kirigami.Units.smallSpacing
                enabled: root.busy === "" || root.busy === modelData.name
                highlighted: grid.activeFocus && grid.currentIndex === index
                Accessible.name: modelData.label + (on ? ", in use" : "")
                onClicked: { grid.currentIndex = index; root.choose(modelData) }

                contentItem: ColumnLayout {
                    spacing: Kirigami.Units.smallSpacing

                    Rectangle {     // a small desktop: wallpaper, a window, the panel
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        radius: Kirigami.Units.cornerRadius
                        color: card.c.background
                        border.width: card.on ? 3 : 1
                        border.color: card.on ? Kirigami.Theme.highlightColor : Kirigami.Theme.disabledTextColor

                        Image {
                            anchors { fill: parent; margins: parent.border.width }
                            source: "file:///usr/local/share/wallpapers/" + card.modelData.ident + "/contents/screenshot.png"
                            fillMode: Image.PreserveAspectCrop
                            asynchronous: true
                        }
                        Rectangle {
                            id: win
                            x: parent.width * 0.26; y: parent.height * 0.14
                            width: parent.width * 0.48; height: parent.height * 0.54
                            radius: 4
                            color: card.c.dark_background
                            border.color: card.c.dark_foreground
                            Rectangle {
                                width: parent.width; height: parent.height * 0.18
                                radius: 4
                                color: card.c.lighter_background
                                Rectangle {
                                    anchors.verticalCenter: parent.verticalCenter
                                    x: parent.width - width * 2
                                    width: parent.height * 0.45; height: width; radius: width / 2
                                    color: card.c.accent
                                }
                            }
                            Column {
                                x: parent.width * 0.07; y: parent.height * 0.3
                                spacing: win.height * 0.075
                                Repeater {
                                    model: [[0.6, "bright_foreground"], [0.8, "foreground"], [0.45, "dark_foreground"]]
                                    Rectangle {
                                        required property var modelData
                                        width: win.width * modelData[0]; height: Math.max(2, win.height * 0.055)
                                        radius: height / 2
                                        color: card.c[modelData[1]]
                                    }
                                }
                                Row {
                                    spacing: win.width * 0.03
                                    Repeater {
                                        model: ["red", "yellow", "green", "blue", "magenta"]
                                        Rectangle {
                                            required property string modelData
                                            width: win.height * 0.13; height: width; radius: 2
                                            color: card.c[modelData]
                                        }
                                    }
                                }
                            }
                        }
                        Rectangle {
                            anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 3 }
                            height: parent.height * 0.12
                            radius: 2
                            color: card.c.dark_background
                            Rectangle {
                                x: parent.height * 0.5; anchors.verticalCenter: parent.verticalCenter
                                width: parent.height * 0.6; height: width; radius: 2
                                color: card.c.accent
                            }
                        }
                    }
                    Controls.Label {
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        font.bold: card.on
                        text: card.modelData.label + (card.on ? "  ✓" : "")
                    }
                }
            }
        }
    }
}
