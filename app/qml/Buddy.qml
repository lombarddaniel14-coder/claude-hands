import QtQuick
import QtQuick.Window
import UI

// The little guy on screen. Not an app window: no frame, no taskbar button, never takes the keyboard
// from what you are doing. Drag him anywhere; click him to type a command; right-click for settings.
// main.py places and shows this window.
Window {
    id: win
    objectName: "buddy"
    title: "Claude Hands"
    color: "transparent"
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
    width: guy.width
    height: guy.height

    property bool dragging: false
    property point pressAt: Qt.point(0, 0)
    readonly property alias mascot: guy

    Connections {
        target: ctl
        function onReact(name) { guy.react(name) }
        function onEmoteNow(name) { guy.emote = ""; guy.emote = name }
    }

    Mascot {
        id: guy
        objectName: "mascot"
        s: ctl.buddySize
        skin: ctl.characterJson ? JSON.parse(ctl.characterJson) : null
        active: win.visible
        mood: ctl.mood
        level: ctl.level
        talking: ctl.talking
        lookX: ctl.look[0]
        lookY: ctl.look[1]
        timerEnd: ctl.timerEnd
        timerTotal: ctl.timerTotal
        timerDone: ctl.timerDone
        watchUnread: ctl.watchUnread
        watchBusy: ctl.watchBusy
        // (a pixel character keeps its size: scaling it would blur its pixels)
        scale: guy.isChar ? 1.0 : hit.pressed && !win.dragging ? 0.94 : hit.containsMouse ? 1.04 : 1.0
        transformOrigin: Item.Bottom
        Behavior on scale { NumberAnimation { duration: Theme.ms(140); easing.type: Easing.OutBack } }
    }

    MouseArea {
        id: hit
        anchors.fill: parent
        anchors.margins: guy.s * 0.12
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        cursorShape: win.dragging ? Qt.ClosedHandCursor : Qt.PointingHandCursor
        onEntered: guy.react("blink")
        onPressed: (m) => { win.dragging = false; win.pressAt = Qt.point(m.x, m.y) }
        onPositionChanged: (m) => {
            if (pressed && !win.dragging && Math.abs(m.x - win.pressAt.x) + Math.abs(m.y - win.pressAt.y) > 6) {
                win.dragging = true
                win.startSystemMove()
            }
        }
        onReleased: win.dragging = false
        onClicked: (m) => {
            if (win.dragging) return
            if (m.button === Qt.RightButton) ctl.showMenu()
            else ctl.clickedBuddy()
        }
    }
}
