import QtQuick
import QtQuick.Window
import UI

// A staged scene for the README's demo GIF: the real character and a copy of his bubble, over a
// pretend desktop. make_media.py moves `t` (seconds) along and grabs frames.
Window {
    id: win
    width: 880
    height: 500
    color: "#0F1320"
    property real t: 0
    readonly property string said: "open notepad and write a hello to Sam"
    readonly property string reply: "Ooh, a note for Sam! On it!"
    readonly property string note: "Hey Sam! The projector idea is happening.\nI'll show you this weekend :)"
    readonly property string phase: t < 0.7 ? "idle" : t < 2.5 ? "listening" : t < 3.2 ? "thinking"
                                  : t < 3.9 ? "reply" : t < 6.1 ? "typing" : "done"

    // the pretend desktop
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            orientation: Gradient.Vertical
            GradientStop { position: 0; color: "#1B2440" }
            GradientStop { position: 1; color: "#2A1C35" }
        }
    }
    Repeater {
        model: [[90, 60, 220, "#3A4F8A"], [620, 40, 160, "#6B3A6E"], [380, 300, 260, "#2E5F6B"]]
        Rectangle { required property var modelData; x: modelData[0]; y: modelData[1]; width: modelData[2]; height: width
                    radius: width / 2; color: modelData[3]; opacity: 0.25 }
    }
    // taskbar
    Rectangle { y: parent.height - 34; width: parent.width; height: 34; color: "#141824"; opacity: 0.92
        Row { anchors.centerIn: parent; spacing: 10
            Repeater { model: 6; Rectangle { width: 22; height: 22; radius: 5; color: index === 2 && win.t > 3.3 ? "#5B8DEF" : "#2C3345" } } } }

    // Notepad, once he opens it
    Rectangle {
        id: pad
        x: 60; y: 52; width: 520; height: 300
        radius: 8
        color: "#FBFBFB"
        opacity: win.t > 3.3 ? 1 : 0
        scale: win.t > 3.3 ? 1 : 0.94
        Behavior on opacity { NumberAnimation { duration: 180 } }
        Behavior on scale { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
        Rectangle { width: parent.width; height: 34; radius: 8; color: "#EEF0F3"
            Rectangle { y: 26; width: parent.width; height: 8; color: "#EEF0F3" }
            Text { x: 14; anchors.verticalCenter: parent.verticalCenter; text: "Untitled - Notepad"; font.pixelSize: 13; color: "#444" } }
        Text {
            x: 18; y: 48; width: parent.width - 36
            font.family: "Consolas"; font.pixelSize: 17; color: "#1E1E1E"; wrapMode: Text.Wrap
            text: {
                const n = Math.max(0, Math.min(win.note.length, Math.floor((win.t - 4.0) * 34)))
                return win.note.slice(0, n) + (win.t > 3.9 && win.t < 6.4 && Math.floor(win.t * 3) % 2 === 0 ? "|" : "")
            }
        }
    }
    // the glow on the window he opened
    Rectangle {
        x: pad.x - 4; y: pad.y - 4; width: pad.width + 8; height: pad.height + 8
        radius: 12; color: "transparent"; border.width: 3; border.color: "#E8865F"
        opacity: win.t > 3.35 && win.t < 4.4 ? 1 - Math.abs(win.t - 3.7) * 1.2 : 0
    }

    // him
    Mascot {
        id: guy
        s: 84
        x: win.width - width - 36
        y: win.height - height - 26
        mood: win.phase === "listening" ? "listening" : win.phase === "thinking" ? "thinking"
            : win.phase === "reply" ? "excited" : win.phase === "typing" ? "typing"
            : win.phase === "done" ? "happy" : "idle"
        level: win.phase === "listening" ? 0.35 + 0.35 * Math.abs(Math.sin(win.t * 9)) : 0
        talking: win.phase === "reply"
        lookX: win.phase === "typing" || win.phase === "reply" ? -1 : 0
    }
    property string lastPhase: ""
    onPhaseChanged: {
        if (phase === "listening") guy.react("perk")
        if (phase === "reply") { guy.react("hop"); guy.emote = ""; guy.emote = "pencil" }
        if (phase === "done") { guy.react("hop"); guy.emote = ""; guy.emote = "sparkle" }
    }

    // his bubble (the same look as the app's)
    Item {
        id: bubble
        readonly property bool you: win.phase === "listening"
        readonly property bool shown: win.phase !== "idle"
        width: Math.min(360, body.implicitWidth + 30)
        height: body.implicitHeight + 24
        x: guy.x + guy.width * 0.28 - width
        y: guy.y + guy.height * 0.32 - height - 14
        opacity: shown ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 150 } }
        readonly property color fill: you ? "#22252B" : "#FFF9F4"
        Rectangle { width: 20; height: 20; rotation: 45; color: bubble.fill; border.width: 1.5
                    border.color: bubble.you ? "#3A3D44" : "#E8A487"; x: bubble.width - 38; y: bubble.height - 12 }
        Rectangle { anchors.fill: parent; radius: 18; color: bubble.fill; border.width: 1.5
                    border.color: bubble.you ? "#3A3D44" : "#E8A487" }
        Column {
            id: body
            x: 15; y: 12; spacing: 6
            Text { visible: !bubble.you && bubble.shown; text: "“" + win.said + "”"; font.pixelSize: 13; color: "#8B7C72"
                   font.family: "Segoe UI" }
            Text {
                visible: win.phase !== "thinking"
                width: Math.min(implicitWidth, 330); wrapMode: Text.Wrap
                font.family: "Segoe UI"; font.pixelSize: 17; font.bold: !bubble.you; font.italic: bubble.you
                color: bubble.you ? "#F3F1EC" : "#2A1D18"
                text: bubble.you ? win.said.slice(0, Math.max(1, Math.floor((win.t - 0.8) * 24)))
                                 : win.reply.slice(0, Math.max(0, Math.floor((win.t - 3.2) * 40)))
            }
            Row { visible: win.phase === "thinking"; spacing: 6; height: 22
                Repeater { model: 3; Rectangle { width: 9; height: 9; radius: 5; color: "#E8865F"
                    y: 6 - 5 * Math.max(0, Math.sin(win.t * 9 - index * 0.9)) } } }
            Column {
                spacing: 3
                visible: win.t > 3.9
                Row { spacing: 7; Text { text: "✓"; color: "#2E9C72"; font.bold: true; font.pixelSize: 13 }
                      Text { text: "Opened Notepad"; color: "#8B7C72"; font.pixelSize: 13; font.family: "Segoe UI" } }
                Row { spacing: 7; visible: win.t > 6.1; Text { text: "✓"; color: "#2E9C72"; font.bold: true; font.pixelSize: 13 }
                      Text { text: "Typed 14 words"; color: "#8B7C72"; font.pixelSize: 13; font.family: "Segoe UI" } }
            }
        }
    }
    // the key being held
    Rectangle {
        x: 24; y: win.height - 34 - 54
        width: keyRow.implicitWidth + 24; height: 36; radius: 18; color: "#141824"; border.color: "#2C3345"
        opacity: win.phase === "listening" ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 150 } }
        Row { id: keyRow; anchors.centerIn: parent; spacing: 8
            Keycap { text: "Right Alt"; lit: true }
            Text { text: "held: talking"; color: "#C9CDD2"; font.pixelSize: 13; anchors.verticalCenter: parent.verticalCenter } }
    }
}
