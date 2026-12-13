import QtQuick
import QtQuick.Window
import UI

// The glow: a see-through window over the whole screen that never takes a click or the keyboard.
// It outlines a window he just moved and ripples where he clicked, so the room can follow.
// main.py shows it only while a glow is playing.
Window {
    id: win
    objectName: "overlay"
    title: "Claude Hands glow"
    color: "transparent"
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus

    readonly property real s: Math.max(1.0, Math.min(1.6, height / 820))
    readonly property alias spotCount: spots.count

    function addSpot(sp) {
        if (sp.rect)
            spots.append({ "px": sp.rect[0], "py": sp.rect[1], "pw": sp.rect[2], "ph": sp.rect[3], "point": false })
        else if (sp.point)
            spots.append({ "px": sp.point[0], "py": sp.point[1], "pw": 0, "ph": 0, "point": true })
    }
    function clearSpots() { spots.clear() }

    ListModel { id: spots }
    Connections {
        target: ctl
        function onGlow(x, y, w, h, isPoint) {
            spots.append({ "px": x, "py": y, "pw": w, "ph": h, "point": isPoint })
        }
    }

    Repeater {
        model: spots
        delegate: Item {
            id: spotItem
            required property real px
            required property real py
            required property real pw
            required property real ph
            required property bool point
            x: point ? px - 60 : px
            y: point ? py - 60 : py
            width: point ? 120 : pw
            height: point ? 120 : ph
            opacity: 0
            Repeater {
                model: spotItem.point ? 0 : 3
                Rectangle {
                    required property int index
                    anchors.fill: parent
                    anchors.margins: -(index * 5 * win.s)
                    radius: 10 * win.s + index * 5 * win.s
                    color: index === 0 ? Qt.rgba(0.91, 0.53, 0.37, 0.07) : "transparent"
                    border.width: index === 0 ? 3 * win.s : 2 * win.s
                    border.color: Qt.rgba(0.91, 0.53, 0.37, index === 0 ? 0.95 : 0.32 - index * 0.1)
                }
            }
            Rectangle {
                visible: spotItem.point
                anchors.centerIn: parent
                width: 14
                height: width
                radius: width / 2
                color: "transparent"
                border.width: 3 * win.s
                border.color: Theme.coral
                NumberAnimation on width { running: spotItem.point; from: 14; to: 110 * win.s; duration: 700; easing.type: Easing.OutCubic }
            }
            Rectangle {
                visible: spotItem.point
                anchors.centerIn: parent
                width: 16 * win.s
                height: width
                radius: width / 2
                color: Theme.coral
            }
            SequentialAnimation {
                running: true
                ParallelAnimation {
                    NumberAnimation { target: spotItem; property: "opacity"; from: 0; to: 1; duration: 140 }
                    NumberAnimation { target: spotItem; property: "scale"; from: spotItem.point ? 0.6 : 1.025; to: 1; duration: 320; easing.type: Easing.OutCubic }
                }
                PauseAnimation { duration: 520 }
                NumberAnimation { target: spotItem; property: "opacity"; to: 0; duration: 520; easing.type: Easing.InCubic }
            }
        }
    }
}
