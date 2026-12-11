import QtQuick
import UI

// A row of choices, one picked. options: [{ value, label }]
Item {
    id: root
    property var options: []
    property string value: ""
    signal picked(string value)
    implicitHeight: 38
    implicitWidth: 260

    Rectangle { anchors.fill: parent; radius: Theme.r; color: Theme.bg; border.width: 1; border.color: Theme.line }
    Rectangle {
        id: thumb
        readonly property int idx: {
            for (let i = 0; i < root.options.length; i++)
                if (root.options[i].value === root.value) return i
            return -1
        }
        visible: idx >= 0
        width: (root.width - 6) / Math.max(1, root.options.length)
        height: root.height - 6
        y: 3
        x: 3 + Math.max(0, idx) * width
        radius: Theme.r - 3
        color: Theme.raised
        border.width: 1
        border.color: Qt.rgba(1, 1, 1, 0.05)
        Behavior on x { NumberAnimation { duration: Theme.ms(Theme.base); easing.type: Easing.OutCubic } }
    }
    Row {
        anchors.fill: parent
        anchors.margins: 3
        Repeater {
            model: root.options
            Item {
                id: opt
                required property var modelData
                width: thumb.width
                height: root.height - 6
                activeFocusOnTab: true
                Accessible.role: Accessible.RadioButton
                Accessible.name: modelData.label
                Keys.onReturnPressed: root.picked(modelData.value)
                Keys.onSpacePressed: root.picked(modelData.value)
                Txt {
                    anchors.centerIn: parent
                    width: parent.width - 8
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    text: opt.modelData.label
                    strong: root.value === opt.modelData.value
                    color: root.value === opt.modelData.value ? Theme.ink : Theme.ink2
                    Behavior on color { ColorAnimation { duration: Theme.ms(Theme.fast) } }
                }
                Rectangle { anchors.fill: parent; radius: Theme.r - 3; color: "transparent"; border.width: 2; border.color: Theme.ink; visible: opt.activeFocus }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.picked(opt.modelData.value) }
            }
        }
    }
}
