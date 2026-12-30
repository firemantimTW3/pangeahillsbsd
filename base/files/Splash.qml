// Shown while Plasma starts: the mark, the name, and a bar that follows KDE's six start-up stages.
import QtQuick

Rectangle {
    id: root
    property int stage            // set by KDE, 1 to 6
    color: "#1E2D2A"

    Column {
        id: content
        anchors.centerIn: parent
        spacing: Math.round(root.height * 0.035)
        opacity: 0
        Image {
            anchors.horizontalCenter: parent.horizontalCenter
            source: "images/logo.svg"
            sourceSize.width: Math.min(root.width * 0.42, 720)
            fillMode: Image.PreserveAspectFit
        }
        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            width: Math.min(root.width * 0.2, 320); height: 4; radius: 2
            color: "#334741"
            Rectangle {
                width: parent.width * Math.min(1, root.stage / 6); height: parent.height; radius: 2
                color: "#A0BFA4"
                Behavior on width { NumberAnimation { duration: 250; easing.type: Easing.OutCubic } }
            }
        }
        OpacityAnimator on opacity { from: 0; to: 1; duration: 400 }
    }
}
