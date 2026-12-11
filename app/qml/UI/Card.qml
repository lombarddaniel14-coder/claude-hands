import QtQuick
import UI

Rectangle {
    property bool hover: false
    radius: Theme.rBig
    color: hover ? Theme.panel2 : Theme.panel
    border.width: 1
    border.color: Theme.line
    Behavior on color { ColorAnimation { duration: Theme.ms(Theme.fast) } }
}
