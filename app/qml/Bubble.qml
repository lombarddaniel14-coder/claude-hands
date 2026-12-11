import QtQuick
import QtQuick.Window
import UI

// His chat bubble. Your words while you talk (dark bubble), then his reply as he works (light bubble),
// written out letter by letter while his mouth moves, with a check for each thing he did.
// Click-through and never takes focus. main.py places it beside him; `side` says which way the tail points.
Window {
    id: win
    objectName: "bubble"
    title: "Claude Hands bubble"
    color: "transparent"
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus
    width: 470 * s
    height: 330 * s

    property string side: "left"        // the bubble sits to the left of him (tail on its right) or to the right
    property bool below: false          // he is near the top of the screen: the bubble hangs below him
    property real s: 1.0
    readonly property string kind: ctl.bubbleKind      // "" | you | claude
    readonly property bool shown: kind !== ""
    readonly property string fullText: ctl.bubbleText
    property int revealed: 0
    readonly property bool revealing: kind === "claude" && revealed < fullText.length
    readonly property alias stepCount: steps.count
    readonly property bool waiting: kind === "claude" && fullText.length === 0

    onRevealingChanged: Qt.callLater(() => ctl.setTalking(win.revealing && win.visible))
    onFullTextChanged: {
        if (kind !== "claude") { revealed = fullText.length; return }
        revealed = 0
        reveal.duration = Math.max(250, Math.min(2600, fullText.length * 24))
        reveal.to = fullText.length
        reveal.restart()
    }
    NumberAnimation { id: reveal; target: win; property: "revealed"; from: 0; duration: 600 }

    ListModel { id: steps }
    Connections {
        target: ctl
        function onStepAdded(text, ok) {
            steps.append({ "label": text, "ok": ok })
            while (steps.count > 3) steps.remove(0)
        }
        function onBubbleReset() { steps.clear() }
    }

    Item {
        id: card
        objectName: "bubbleCard"
        readonly property real tail: 14 * win.s
        width: Math.min(win.width - 8, body.implicitWidth + 30 * win.s)
        height: body.implicitHeight + 24 * win.s
        x: win.side === "left" ? win.width - width - 4 : 4
        y: win.below ? tail + 4 : win.height - height - tail - 4
        opacity: win.shown ? 1 : 0
        scale: win.shown ? 1 : 0.6
        transformOrigin: win.below ? (win.side === "left" ? Item.TopRight : Item.TopLeft)
                                   : (win.side === "left" ? Item.BottomRight : Item.BottomLeft)
        Behavior on opacity { NumberAnimation { duration: Theme.ms(win.shown ? 140 : 220) } }
        Behavior on scale { NumberAnimation { duration: Theme.ms(260); easing.type: Easing.OutBack; easing.overshoot: 1.4 } }
        Behavior on width { NumberAnimation { duration: Theme.ms(180); easing.type: Easing.OutCubic } }
        Behavior on height { NumberAnimation { duration: Theme.ms(180); easing.type: Easing.OutCubic } }

        readonly property color fill: win.kind === "you" ? "#22252B" : "#FFF9F4"
        readonly property color edge: win.kind === "you" ? Qt.rgba(1, 1, 1, 0.12) : Qt.rgba(0.91, 0.53, 0.37, 0.55)
        readonly property color text: win.kind === "you" ? "#F3F1EC" : "#2A1D18"
        readonly property color soft: win.kind === "you" ? "#A9A49B" : "#8B7C72"

        // shadow
        Repeater {
            model: 3
            Rectangle {
                required property int index
                anchors.fill: bg
                anchors.margins: -(index + 1) * 3 * win.s
                anchors.topMargin: -(index + 1) * 1.5 * win.s
                radius: bg.radius + (index + 1) * 3 * win.s
                color: Qt.rgba(0, 0, 0, 0.09 - index * 0.025)
            }
        }
        // tail
        Rectangle {
            width: 20 * win.s
            height: width
            rotation: 45
            color: card.fill
            border.width: 1.5
            border.color: card.edge
            x: win.side === "left" ? card.width - width - 18 * win.s : 18 * win.s
            y: win.below ? -height / 2 + 2 : card.height - height / 2 - 2
            antialiasing: true
        }
        Rectangle {
            id: bg
            anchors.fill: parent
            radius: 18 * win.s
            color: card.fill
            border.width: 1.5
            border.color: card.edge
            Behavior on color { ColorAnimation { duration: Theme.ms(200) } }
        }

        Column {
            id: body
            x: 15 * win.s
            y: 12 * win.s
            spacing: 6 * win.s
            readonly property real maxW: win.width - 46 * win.s

            // what he heard, small, above his reply
            Txt {
                objectName: "heardLine"
                visible: win.kind === "claude" && ctl.heard.length > 0
                text: "“" + ctl.heard + "”"
                size: 12.5 * win.s
                color: card.soft
                elide: Text.ElideRight
                width: Math.min(implicitWidth, body.maxW)
            }
            // the words
            Txt {
                id: words
                objectName: "bubbleText"
                visible: !win.waiting
                text: win.kind === "you" ? (win.fullText || "…") : win.fullText.slice(0, win.revealed)
                size: 17 * win.s
                strong: win.kind === "claude"
                color: card.text
                font.italic: win.kind === "you"
                wrapMode: Text.Wrap
                width: Math.min(measure.implicitWidth + 2, body.maxW)
                lineHeight: 1.08
                Text { id: measure; visible: false; text: win.kind === "you" ? (win.fullText || "…") : win.fullText
                       font: words.font }
            }
            // typing dots while he thinks
            Row {
                visible: win.waiting
                spacing: 6 * win.s
                height: 22 * win.s
                Repeater {
                    model: 3
                    Rectangle {
                        id: dot
                        required property int index
                        width: 9 * win.s; height: width; radius: width / 2
                        color: "#E8865F"
                        y: (22 * win.s - height) / 2
                        transform: Translate { id: lift }
                        SequentialAnimation {
                            running: win.waiting && win.visible
                            loops: Animation.Infinite
                            PauseAnimation { duration: dot.index * 120 }
                            NumberAnimation { target: lift; property: "y"; to: -6 * win.s; duration: 200; easing.type: Easing.OutQuad }
                            NumberAnimation { target: lift; property: "y"; to: 0; duration: 200; easing.type: Easing.InQuad }
                            PauseAnimation { duration: 360 - dot.index * 120 }
                        }
                    }
                }
            }
            // what he did
            Column {
                visible: win.kind === "claude" && steps.count > 0
                spacing: 3 * win.s
                Repeater {
                    model: steps
                    Row {
                        required property string label
                        required property bool ok
                        spacing: 7 * win.s
                        Txt { text: ok ? "✓" : "✕"; size: 13 * win.s; strong: true; color: ok ? "#2E9C72" : "#D24B4B" }
                        Txt { text: label; size: 13 * win.s; color: card.soft; elide: Text.ElideRight; width: Math.min(implicitWidth, body.maxW - 24 * win.s) }
                    }
                }
            }
        }
    }
}
