import QtQuick
import UI

// A switch with a label to its right. Clicking anywhere on the row flips it.
Item {
    id: root
    property bool checked: false
    property string text: ""
    property string note: ""
    property color onColor: Theme.coral
    signal toggled(bool checked)
    implicitHeight: Math.max(28, col.implicitHeight)
    implicitWidth: 46 + 14 + Math.max(lbl.implicitWidth, noteTxt.implicitWidth)
    activeFocusOnTab: enabled
    opacity: enabled ? 1 : 0.45
    Accessible.role: Accessible.CheckBox
    Accessible.name: text
    Accessible.checked: checked
    Keys.onSpacePressed: if (enabled) root.toggled(!root.checked)
    Keys.onReturnPressed: if (enabled) root.toggled(!root.checked)

    Rectangle {
        id: track
        width: 46
        height: 26
        radius: 13
        y: (col.implicitHeight > 30 ? 2 : (root.height - height) / 2)
        color: root.checked ? root.onColor : Theme.raised
        border.width: 1
        border.color: root.checked ? Qt.darker(root.onColor, 1.2) : Theme.line
        Behavior on color { ColorAnimation { duration: Theme.ms(Theme.base) } }
        Rectangle {
            width: 20
            height: 20
            radius: 10
            y: 3
            x: root.checked ? track.width - width - 3 : 3
            color: root.checked ? Theme.coralInk : Theme.ink2
            Behavior on x { NumberAnimation { duration: Theme.ms(Theme.base); easing.type: Easing.OutBack; easing.overshoot: 1.4 } }
            Behavior on color { ColorAnimation { duration: Theme.ms(Theme.base) } }
        }
    }
    Column {
        id: col
        anchors.left: track.right
        anchors.leftMargin: 14
        anchors.right: parent.right
        spacing: 2
        Txt { id: lbl; text: root.text; size: 14; width: parent.width; wrapMode: Text.Wrap; visible: text.length > 0; topPadding: 3 }
        Txt { id: noteTxt; text: root.note; size: 12; color: Theme.ink3; width: parent.width; wrapMode: Text.Wrap; visible: text.length > 0 }
    }
    Rectangle { anchors.fill: track; anchors.margins: -3; radius: 16; color: "transparent"; border.width: 2; border.color: Theme.ink; visible: root.activeFocus }
    MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        enabled: root.enabled
        onClicked: { root.forceActiveFocus(); root.toggled(!root.checked) }
    }
}
