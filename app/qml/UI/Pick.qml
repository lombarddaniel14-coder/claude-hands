import QtQuick
import UI

// A drop-down. options: [{ label }]; index is the picked one.
Item {
    id: root
    property var options: []
    property int index: -1
    property string placeholder: "Choose"
    property string emptyText: "Nothing to choose"
    property bool busy: false
    property string busyText: "Looking…"
    signal picked(int index)
    implicitHeight: 40
    implicitWidth: 260
    z: menu.visible ? 30 : 0
    activeFocusOnTab: true
    Accessible.role: Accessible.ComboBox
    Accessible.name: placeholder
    Keys.onReturnPressed: menu.shown = !menu.shown
    Keys.onSpacePressed: menu.shown = !menu.shown
    Keys.onEscapePressed: menu.shown = false
    onActiveFocusChanged: if (!activeFocus) menu.shown = false

    Rectangle {
        anchors.fill: parent
        radius: Theme.r
        color: hit.containsMouse ? Theme.raised : Theme.panel2
        border.width: root.activeFocus ? 2 : 1
        border.color: root.activeFocus ? Theme.coral : Theme.line
        Behavior on color { ColorAnimation { duration: Theme.ms(Theme.fast) } }
        Txt {
            anchors.left: parent.left
            anchors.right: caret.left
            anchors.leftMargin: 14
            anchors.rightMargin: 6
            anchors.verticalCenter: parent.verticalCenter
            elide: Text.ElideRight
            text: root.busy ? root.busyText : (root.index >= 0 && root.index < root.options.length ? root.options[root.index].label : root.placeholder)
            color: root.index >= 0 && !root.busy ? Theme.ink : Theme.ink2
        }
        Txt {
            id: caret
            text: "▾"
            color: Theme.ink2
            anchors.right: parent.right
            anchors.rightMargin: 14
            anchors.verticalCenter: parent.verticalCenter
            rotation: menu.shown ? 180 : 0
            Behavior on rotation { NumberAnimation { duration: Theme.ms(Theme.base) } }
        }
        MouseArea {
            id: hit
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: { root.forceActiveFocus(); menu.shown = !menu.shown }
        }
    }
    Rectangle {
        id: menu
        property bool shown: false
        visible: opacity > 0.01
        opacity: shown ? 1 : 0
        y: root.height + (shown ? 6 : 0)
        width: root.width
        height: Math.min(240, list.implicitHeight + 8)
        radius: Theme.r
        color: Theme.panel2
        border.width: 1
        border.color: Theme.line
        Behavior on opacity { NumberAnimation { duration: Theme.ms(Theme.fast) } }
        Behavior on y { NumberAnimation { duration: Theme.ms(Theme.fast); easing.type: Easing.OutCubic } }
        Column {
            id: list
            x: 4
            y: 4
            width: parent.width - 8
            Repeater {
                model: root.options
                Rectangle {
                    id: opt
                    required property var modelData
                    required property int index
                    width: list.width
                    height: 36
                    radius: Theme.r - 3
                    color: row.containsMouse ? Theme.raised : "transparent"
                    Txt {
                        anchors.left: parent.left
                        anchors.leftMargin: 10
                        anchors.right: parent.right
                        anchors.rightMargin: 10
                        anchors.verticalCenter: parent.verticalCenter
                        text: opt.modelData.label
                        elide: Text.ElideRight
                        strong: opt.index === root.index
                    }
                    MouseArea {
                        id: row
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: { menu.shown = false; root.picked(opt.index) }
                    }
                }
            }
            Txt { visible: root.options.length === 0; text: root.emptyText; color: Theme.ink2; padding: 10 }
        }
    }
}
