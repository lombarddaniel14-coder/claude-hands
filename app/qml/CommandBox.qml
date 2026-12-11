import QtQuick
import QtQuick.Window
import UI

// Click him (or tap Right Alt): a reply bubble to type a command into, beside him. Enter runs it in the
// window you were using; Esc, or clicking anywhere else, closes it. Up and Down walk through earlier ones.
Window {
    id: win
    objectName: "commandBox"
    title: "Claude Hands"
    color: "transparent"
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
    width: 520 * s
    height: 92 * s

    property real s: 1.0
    property string side: "left"
    property bool closing: false
    property int histIndex: -1
    readonly property alias text: input.text
    readonly property var pastCommands: {
        const out = []
        const h = ctl.history
        for (let i = 0; i < h.length; i++)
            if (h[i].source === "typed" || h[i].source === "voice")
                if (out.indexOf(h[i].text) < 0) out.push(h[i].text)
        return out
    }

    function opened() {
        closing = false
        histIndex = -1
        input.text = ""
        input.forceActiveFocus()
        appear.restart()
    }
    function submit() {
        if (closing) return
        closing = true
        ctl.submitTyped(input.text)
    }
    function dismiss() {
        if (closing) return
        closing = true
        ctl.cancelTyped()
    }

    onActiveChanged: if (!active && visible && !closing) dismiss()

    Item {
        id: box
        x: 8 * win.s
        y: 8 * win.s
        width: win.width - 16 * win.s
        height: 58 * win.s
        ParallelAnimation {
            id: appear
            NumberAnimation { target: box; property: "opacity"; from: 0; to: 1; duration: Theme.ms(150) }
            NumberAnimation { target: box; property: "scale"; from: 0.7; to: 1; duration: Theme.ms(260); easing.type: Easing.OutBack }
        }
        transformOrigin: win.side === "left" ? Item.BottomRight : Item.BottomLeft

        Repeater {
            model: 3
            Rectangle {
                required property int index
                anchors.fill: field
                anchors.margins: -(index + 1) * 3 * win.s
                radius: field.radius + (index + 1) * 3 * win.s
                color: Qt.rgba(0, 0, 0, 0.1 - index * 0.03)
            }
        }
        Rectangle {        // tail toward him
            width: 20 * win.s
            height: width
            rotation: 45
            color: "#FFF9F4"
            border.width: 2
            border.color: Theme.coral
            x: win.side === "left" ? box.width - width - 22 * win.s : 22 * win.s
            y: box.height - height / 2 - 2
        }
        Rectangle {
            id: field
            anchors.fill: parent
            radius: 20 * win.s
            color: "#FFF9F4"
            border.width: 2
            border.color: Theme.coral

            TextInput {
                id: input
                objectName: "commandInput"
                anchors.left: parent.left
                anchors.leftMargin: 18 * win.s
                anchors.right: hint.left
                anchors.rightMargin: 10 * win.s
                anchors.verticalCenter: parent.verticalCenter
                color: "#2A1D18"
                selectionColor: Theme.coral
                selectedTextColor: "white"
                font.family: Theme.body
                font.pixelSize: 18 * win.s
                clip: true
                selectByMouse: true
                maximumLength: 600
                Keys.onReturnPressed: win.submit()
                Keys.onEnterPressed: win.submit()
                Keys.onEscapePressed: win.dismiss()
                Keys.onUpPressed: {
                    const p = win.pastCommands
                    if (win.histIndex + 1 < p.length) { win.histIndex++; input.text = p[win.histIndex] }
                }
                Keys.onDownPressed: {
                    const p = win.pastCommands
                    if (win.histIndex > 0) { win.histIndex--; input.text = p[win.histIndex] }
                    else { win.histIndex = -1; input.text = "" }
                }
            }
            Txt {
                anchors.left: input.left
                anchors.verticalCenter: parent.verticalCenter
                visible: input.text.length === 0
                text: "What should I do?"
                size: 18 * win.s
                color: "#9A8B80"
            }
            Row {
                id: hint
                anchors.right: parent.right
                anchors.rightMargin: 12 * win.s
                anchors.verticalCenter: parent.verticalCenter
                spacing: 5
                Keycap { text: "Enter"; anchors.verticalCenter: parent.verticalCenter; lit: input.text.length > 0 }
                Keycap { text: "Esc"; anchors.verticalCenter: parent.verticalCenter }
            }
        }
    }
}
