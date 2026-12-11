import QtQuick
import UI

// kind: "primary" (coral), "plain" (panel), "quiet" (text only), "danger"
Item {
    id: root
    property string text: ""
    property string kind: "plain"
    property bool small: false
    signal clicked()

    implicitHeight: small ? 32 : 40
    implicitWidth: Math.max(small ? 56 : 76, label.implicitWidth + (small ? 22 : 32))
    activeFocusOnTab: enabled
    opacity: enabled ? 1 : 0.42
    Accessible.role: Accessible.Button
    Accessible.name: text
    Accessible.onPressAction: if (enabled) clicked()
    Keys.onReturnPressed: if (enabled) clicked()
    Keys.onEnterPressed: if (enabled) clicked()
    Keys.onSpacePressed: if (enabled) clicked()
    Behavior on opacity { NumberAnimation { duration: Theme.ms(Theme.fast) } }

    readonly property color fill: kind === "primary" ? (area.containsMouse ? Qt.lighter(Theme.coral, 1.08) : Theme.coral)
                                : kind === "danger" ? (area.containsMouse ? Qt.rgba(0.94, 0.45, 0.45, 0.26) : Qt.rgba(0.94, 0.45, 0.45, 0.13))
                                : kind === "quiet" ? (area.containsMouse ? Theme.panel2 : "transparent")
                                : (area.containsMouse ? Theme.raised : Theme.panel2)

    Rectangle {
        anchors.fill: parent
        radius: Theme.r
        color: root.fill
        border.width: root.kind === "plain" ? 1 : 0
        border.color: Theme.line
        scale: area.pressed ? 0.965 : 1
        Behavior on scale { NumberAnimation { duration: Theme.ms(Theme.fast); easing.type: Easing.OutCubic } }
        Behavior on color { ColorAnimation { duration: Theme.ms(Theme.fast) } }

        Txt {
            id: label
            anchors.centerIn: parent
            text: root.text
            size: root.small ? 13 : 14
            strong: true
            color: root.kind === "primary" ? Theme.coralInk : root.kind === "danger" ? Theme.bad : Theme.ink
        }
    }
    Rectangle {
        anchors.fill: parent
        anchors.margins: -3
        radius: Theme.r + 3
        color: "transparent"
        border.width: 2
        border.color: Theme.ink
        visible: root.activeFocus
    }
    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        enabled: root.enabled
        cursorShape: Qt.PointingHandCursor
        onClicked: root.clicked()
    }
}
