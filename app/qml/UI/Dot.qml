import QtQuick
import UI

// A status light. pulse: breathes while true.
Item {
    id: root
    property color color: Theme.good
    property bool pulse: false
    property int size: 10
    implicitWidth: size
    implicitHeight: size
    Rectangle {
        id: halo
        anchors.centerIn: parent
        width: root.size
        height: root.size
        radius: width / 2
        color: root.color
        opacity: 0
        SequentialAnimation on scale {
            running: root.pulse && !Theme.reduce && root.visible
            loops: Animation.Infinite
            NumberAnimation { from: 1; to: 2.6; duration: 1400; easing.type: Easing.OutCubic }
        }
        SequentialAnimation on opacity {
            running: root.pulse && !Theme.reduce && root.visible
            loops: Animation.Infinite
            NumberAnimation { from: 0.55; to: 0; duration: 1400; easing.type: Easing.OutCubic }
        }
    }
    Rectangle {
        anchors.centerIn: parent
        width: root.size
        height: root.size
        radius: width / 2
        color: root.color
        Behavior on color { ColorAnimation { duration: Theme.ms(Theme.base) } }
    }
}
