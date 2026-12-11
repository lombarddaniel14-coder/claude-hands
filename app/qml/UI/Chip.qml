import QtQuick
import UI

// A small label. Clickable when `clickable` is set.
Rectangle {
    id: root
    property string text: ""
    property color tint: Theme.ink2
    property bool clickable: false
    property bool filled: false
    signal clicked()
    implicitHeight: 26
    implicitWidth: label.implicitWidth + 20
    radius: 13
    color: filled ? Qt.rgba(tint.r, tint.g, tint.b, 0.16) : (hit.containsMouse ? Theme.raised : "transparent")
    border.width: 1
    border.color: filled ? Qt.rgba(tint.r, tint.g, tint.b, 0.38) : Theme.line
    scale: hit.pressed ? 0.96 : 1
    Behavior on scale { NumberAnimation { duration: Theme.ms(Theme.fast) } }
    Behavior on color { ColorAnimation { duration: Theme.ms(Theme.fast) } }
    activeFocusOnTab: clickable
    Accessible.role: clickable ? Accessible.Button : Accessible.StaticText
    Accessible.name: text
    Keys.onReturnPressed: if (clickable) clicked()
    Keys.onSpacePressed: if (clickable) clicked()

    Txt { id: label; anchors.centerIn: parent; text: root.text; size: 12; strong: root.filled; color: root.filled ? root.tint : Theme.ink2 }
    Rectangle { anchors.fill: parent; anchors.margins: -3; radius: 16; color: "transparent"; border.width: 2; border.color: Theme.ink; visible: root.activeFocus }
    MouseArea {
        id: hit
        anchors.fill: parent
        enabled: root.clickable
        hoverEnabled: root.clickable
        cursorShape: root.clickable ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: root.clicked()
    }
}
