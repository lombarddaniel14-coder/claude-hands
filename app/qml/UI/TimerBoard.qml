import QtQuick

// The timer she holds up, in the same pixel style as she is: minutes left in big pixel digits (seconds in
// the last minute, in coral), a bar underneath that drains, and a stopwatch knob on top. When time is up,
// 00 blinks. No sound, ever. It reads the clock once a second (four times in the last minute), nothing more.
Item {
    id: root
    property real unit: 4                 // one cell, in screen pixels
    property real endMs: 0                // when it ends (ms since 1970); 0 = not running
    property real totalMs: 0
    property real fixedLeftMs: -1         // >= 0: show this instead of reading the clock (the README video's time-lapse)
    property bool done: false
    property bool active: true
    property bool knob: true
    property color face: "#FBF8F1"
    property color ink: "#2A1F28"
    property color hot: "#E8553F"
    property real now: Date.now()

    readonly property real leftMs: fixedLeftMs >= 0 ? fixedLeftMs : Math.max(0, endMs - now)
    readonly property bool lastMinute: !done && (endMs > 0 || fixedLeftMs >= 0) && leftMs < 60000
    readonly property int shown: done ? 0 : lastMinute ? Math.ceil(leftMs / 1000) : Math.min(99, Math.ceil(leftMs / 60000))
    readonly property real frac: done ? 0 : totalMs > 0 ? Math.min(1, leftMs / totalMs) : 0
    property bool blinkOff: false

    readonly property real knobH: knob ? 0.6 : 0
    width: unit * 9
    height: unit * (7.25 + knobH)

    readonly property var digits: [
        ["XXX", "X.X", "X.X", "X.X", "XXX"], [".X.", "XX.", ".X.", ".X.", "XXX"],
        ["XXX", "..X", "XXX", "X..", "XXX"], ["XXX", "..X", ".XX", "..X", "XXX"],
        ["X.X", "X.X", "XXX", "..X", "..X"], ["XXX", "X..", "XXX", "..X", "XXX"],
        ["XXX", "X..", "XXX", "X.X", "XXX"], ["XXX", "..X", "..X", ".X.", ".X."],
        ["XXX", "X.X", "XXX", "X.X", "XXX"], ["XXX", "X.X", "XXX", "..X", "XXX"]]

    Timer {
        interval: root.lastMinute ? 250 : 1000
        repeat: true
        triggeredOnStart: true
        running: root.active && root.visible && root.endMs > 0 && !root.done && root.fixedLeftMs < 0
        onTriggered: root.now = Date.now()
    }
    Timer {
        interval: 520; repeat: true
        running: root.active && root.visible && root.done
        onTriggered: root.blinkOff = !root.blinkOff
        onRunningChanged: if (!running) root.blinkOff = false
    }

    // the stopwatch knob
    Rectangle {
        visible: root.knob
        x: root.unit * 3.75; y: 0
        width: root.unit * 1.5; height: root.unit * 0.75
        color: root.ink
    }
    // a hard pixel shadow, the board, its outline
    Rectangle { x: root.unit * 0.5; y: root.unit * (root.knobH + 0.5); width: root.width; height: root.unit * 7.25; color: Qt.rgba(0, 0, 0, 0.22) }
    Rectangle {
        y: root.unit * root.knobH
        width: root.width; height: root.unit * 7.25
        color: root.face
        border.width: Math.max(1, root.unit * 0.5)
        border.color: root.ink
    }
    // the digits
    Repeater {
        model: 2
        Pixel {
            required property int index
            unit: root.unit
            x: root.unit * (1 + index * 4)
            y: root.unit * (root.knobH + 0.75)
            visible: !root.blinkOff
            color: root.lastMinute || root.done ? root.hot : root.ink
            rows: root.digits[index === 0 ? Math.floor(root.shown / 10) % 10 : root.shown % 10]
        }
    }
    // the bar: how much is left
    Rectangle {
        x: root.unit; y: root.unit * (root.knobH + 6.25)
        width: root.unit * 7; height: Math.max(1, root.unit * 0.5)
        color: Qt.rgba(0, 0, 0, 0.12)
        Rectangle {
            width: parent.width * root.frac
            height: parent.height
            color: root.lastMinute || root.done ? root.hot : "#5B8DEF"
            Behavior on width { NumberAnimation { duration: 400 } }
        }
    }
}
