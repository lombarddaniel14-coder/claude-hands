import QtQuick
import UI

// A keyboard key, drawn: "Right Alt", "Esc".
Rectangle {
    id: root
    property string text: ""
    property bool lit: false
    implicitWidth: Math.max(46, label.implicitWidth + 24)
    implicitHeight: 34
    radius: 8
    color: lit ? Theme.coral : Theme.raised
    border.width: 1
    border.color: lit ? Theme.coralDeep : Theme.line
    Behavior on color { ColorAnimation { duration: Theme.ms(Theme.fast) } }
    Rectangle {      // the key's lower lip
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: 4
        radius: 8
        color: Qt.rgba(0, 0, 0, 0.25)
    }
    Txt {
        id: label
        anchors.centerIn: parent
        anchors.verticalCenterOffset: -1
        text: root.text
        size: 13
        strong: true
        color: root.lit ? Theme.coralInk : Theme.ink
        font.family: Theme.display
    }
}
