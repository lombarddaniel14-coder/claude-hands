import QtQuick
import UI

// A vertical scroll area with a thin bar. Put one Column (or Item with implicitHeight) inside.
Flickable {
    id: root
    default property alias content: inner.data
    contentWidth: width
    contentHeight: inner.childrenRect.height + 24
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    flickDeceleration: 4000
    Item { id: inner; width: root.width; height: childrenRect.height }
    Rectangle {
        parent: root
        visible: root.contentHeight > root.height + 2
        x: root.width - 6
        y: (root.height - height) * (root.contentY / Math.max(1, root.contentHeight - root.height))
        width: 4
        height: Math.max(36, root.height * root.height / Math.max(1, root.contentHeight))
        radius: 2
        color: Theme.line
        opacity: root.moving ? 1 : 0.6
        Behavior on opacity { NumberAnimation { duration: Theme.ms(Theme.base) } }
    }
}
