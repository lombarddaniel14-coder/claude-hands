import QtQuick
import UI

// The mark: eight soft rays around a point. It breathes when idle, swells with your voice while
// listening, turns while Claude thinks, and settles into a check when the job is done.
Item {
    id: root
    property string mode: "idle"        // idle | listening | thinking | acting | done | error
    property real level: 0
    property color color: Theme.coral
    property int size: 34
    property bool active: true          // false while its window is hidden: no animation ticks, no CPU
    width: size
    height: size

    readonly property real swell: mode === "listening" ? 0.78 + level * 0.5 : 1.0

    Item {
        id: rays
        anchors.centerIn: parent
        width: root.size
        height: root.size
        opacity: root.mode === "done" ? 0 : 1
        scale: root.mode === "done" ? 0.4 : root.swell
        Behavior on opacity { NumberAnimation { duration: Theme.ms(Theme.base) } }
        Behavior on scale { NumberAnimation { duration: Theme.ms(90); easing.type: Easing.OutQuad } }

        Repeater {
            model: 8
            Rectangle {
                required property int index
                readonly property bool longRay: index % 2 === 0
                width: root.size * 0.15
                height: root.size * (longRay ? 0.5 : 0.36)
                radius: width / 2
                color: root.mode === "error" ? Theme.amber : root.color
                x: (root.size - width) / 2
                y: root.size / 2 - height
                transform: Rotation { origin.x: width / 2; origin.y: height; angle: index * 45 }
                antialiasing: true
                Behavior on color { ColorAnimation { duration: Theme.ms(Theme.base) } }
            }
        }
        RotationAnimation on rotation {
            running: root.active && (root.mode === "thinking" || root.mode === "acting")
            from: 0; to: 360
            duration: root.mode === "thinking" ? 1400 : 2600
            loops: Animation.Infinite
        }
        SequentialAnimation on opacity {
            running: root.active && root.mode === "idle"
            loops: Animation.Infinite
            NumberAnimation { to: 0.55; duration: 1400; easing.type: Easing.InOutSine }
            NumberAnimation { to: 1.0; duration: 1400; easing.type: Easing.InOutSine }
        }
    }

    // the check
    Canvas {
        id: tick
        anchors.fill: parent
        opacity: root.mode === "done" ? 1 : 0
        scale: root.mode === "done" ? 1 : 0.6
        Behavior on opacity { NumberAnimation { duration: Theme.ms(Theme.base) } }
        Behavior on scale { NumberAnimation { duration: Theme.ms(Theme.slow); easing.type: Easing.OutBack; easing.overshoot: 2.2 } }
        onPaint: {
            const c = getContext("2d")
            c.reset()
            c.lineWidth = root.size * 0.13
            c.lineCap = "round"
            c.lineJoin = "round"
            c.strokeStyle = Theme.good
            c.beginPath()
            c.moveTo(root.size * 0.2, root.size * 0.53)
            c.lineTo(root.size * 0.42, root.size * 0.74)
            c.lineTo(root.size * 0.8, root.size * 0.3)
            c.stroke()
        }
        Component.onCompleted: requestPaint()
    }
}
