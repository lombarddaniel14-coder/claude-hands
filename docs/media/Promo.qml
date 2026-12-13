import QtQuick
import QtQuick.Window
import UI

// The README's 30-second promo: the real character (UI/Mascot.qml) over a pretend desktop, in eight beats.
// make_promo.py renders it frame by frame with Qt's fixed animation step, so it never stutters.
//   0.0 title · 2.6 talk + write · 8.4 windows · 11.4 watch mode · 16.8 timer · 21.8 notes · 24.6 remember · 27.4 end
Window {
    id: win
    width: tall ? 1600 : 1280
    height: tall ? 1280 : 720
    color: "#0B0E17"

    // tall = the 4:5 cut for phone feeds (LinkedIn): captions in a band on top, a taller desktop under them
    property bool tall: false
    readonly property real deskY: tall ? 300 : 0                 // top of the desktop (snapped windows start here)
    readonly property real deskH: scene.height - deskY
    readonly property real appsY: tall ? 350 : 0                 // the app windows sit this much lower
    readonly property real zoom: tall ? 1.3 : 1                  // and this much bigger, like his bubble
    readonly property real titleY: tall ? 1000 : 430             // the title and end card text

    property var skin: null                       // a character.json for a private version; null = the Claude guy
    readonly property bool isChar: !!skin
    readonly property string heCap: isChar ? "She" : "He"
    readonly property string him: isChar ? "her" : "him"

    // animation time; a frame every 32 ms of it plays at 30 fps (so t is in video seconds)
    property real clock: 0
    NumberAnimation on clock { from: 0; to: 100000000; duration: 100000000 }
    readonly property real t: clock / 32 / 30

    function ramp(a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function easeOut(x) { return 1 - Math.pow(1 - x, 3) }
    function easeInOut(x) { return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2 }
    function within(a, b) { return t >= a && t < b }
    function shownFor(a, b, f) { return Math.min(ramp(a, a + f), 1 - ramp(b - f, b)) }
    function typed(s, a, cps) { return s.slice(0, Math.max(0, Math.min(s.length, Math.floor((t - a) * cps)))) }
    function lerp(a, b, x) { return a + (b - a) * x }

    // ------------------------------------------------------------------ parts ---
    component AppWindow: Item {
        id: aw
        property string title: ""
        property color bar: "#F3F3F3"
        property color body: "#FFFFFF"
        property color ink: "#333333"
        property real shown: 0                    // 0..1: pops in
        property real zoom: 1
        default property alias content: inner.data
        opacity: shown
        scale: (0.94 + 0.06 * shown) * zoom
        Repeater {     // shadow
            model: 3
            Rectangle { required property int index; anchors.fill: parent; anchors.margins: -(index + 1) * 4; anchors.topMargin: -(index + 1) * 2
                        radius: 12 + (index + 1) * 4; color: Qt.rgba(0, 0, 0, 0.12 - index * 0.035) }
        }
        Rectangle { anchors.fill: parent; radius: 10; color: aw.body; clip: true
            Rectangle { width: parent.width; height: 38; color: aw.bar
                Text { x: 16; anchors.verticalCenter: parent.verticalCenter; text: aw.title; font.family: Theme.body; font.pixelSize: 15; color: aw.ink }
                Row { anchors.right: parent.right; anchors.rightMargin: 16; anchors.verticalCenter: parent.verticalCenter; spacing: 22
                    Repeater { model: ["–", "□", "✕"]; Text { required property var modelData; text: modelData; font.pixelSize: 15; color: aw.ink; opacity: 0.7 } } }
            }
            Item { id: inner; y: 38; width: parent.width; height: parent.height - 38 }
        }
    }
    component Glow: Rectangle {
        property Item target
        property real a: 0
        x: target ? target.x - 5 : 0; y: target ? target.y - 5 : 0
        width: target ? target.width + 10 : 0; height: target ? target.height + 10 : 0
        radius: 14; color: "transparent"; border.width: 4; border.color: "#E8865F"; opacity: a
        scale: target ? target.scale : 1
    }

    // ------------------------------------------------------------------ timing and layout ---
    readonly property string note: "Beach packing list\n\n- Sunscreen\n- Towels and a blanket\n- Snacks and water\n- Speaker\n- Volleyball"
    readonly property real snapL: easeInOut(ramp(9.6, 10.0))
    readonly property real snapR: easeInOut(ramp(9.95, 10.35))
    readonly property var code: ["def check(score):", "    if score > 10", "        print(\"You win!\")", "    return score"]
    readonly property string phase:
        t < 2.6 ? "title"
        : t < 2.8 ? "idle" : t < 4.5 ? "listening" : t < 5.0 ? "thinking" : t < 5.6 ? "reply" : t < 7.6 ? "typing" : t < 8.4 ? "done"
        : t < 8.6 ? "idle" : t < 9.3 ? "listening" : t < 9.6 ? "reply" : t < 10.4 ? "working" : t < 11.4 ? "done"
        : t < 11.5 ? "idle" : t < 14.4 ? "watching" : t < 16.5 ? "spotted" : t < 16.8 ? "watching"
        : t < 17.0 ? "idle" : t < 20.6 ? "timer" : t < 21.25 ? "alarm" : t < 21.8 ? "love"
        : t < 22.0 ? "idle" : t < 24.6 ? "notes"
        : t < 24.7 ? "idle" : t < 25.7 ? "listening" : t < 27.4 ? "love"
        : "end"
    readonly property real homeX: scene.width - guy.width - 48
    readonly property real homeY: scene.height - 44 - guy.height - 4
    readonly property real centreX: (scene.width - guy.width) / 2
    readonly property real centreY: titleY - 26 - guy.height              // his feet just above the title
    readonly property real bigScale: Math.min(tall ? 2.2 : 2.0, (titleY - 26 - (tall ? 260 : 28)) / guy.height)
    readonly property real toHome: easeInOut(ramp(2.15, 2.75))
    readonly property real toCentre: easeInOut(ramp(27.4, 28.0))
    property real lastT: -1
    onTChanged: {
        const at = (x) => lastT < x && t >= x
        if (at(0.5)) guy.react("wave")
        if (at(1.4)) { guy.react("hop"); guy.emote = ""; guy.emote = "sparkle" }
        if (at(2.8)) guy.react("perk")
        if (at(5.0)) { guy.react("hop"); guy.emote = ""; guy.emote = "pencil" }
        if (at(7.6)) { guy.react("hop"); guy.emote = ""; guy.emote = "sparkle" }
        if (at(8.6)) guy.react("perk")
        if (at(9.35)) guy.react("nod")
        if (at(10.4)) { guy.react("hop"); guy.emote = ""; guy.emote = "sparkle" }
        if (at(13.7)) { guy.react("perk"); guy.emote = ""; guy.emote = "bang" }
        if (at(17.0)) guy.react("nod")
        if (at(21.25)) { guy.react("hop"); guy.emote = ""; guy.emote = "heart" }
        if (at(22.15)) { guy.emote = ""; guy.emote = "pencil" }
        for (const s of [22.5, 23.0, 23.5, 24.0, 24.4]) if (at(s)) guy.react("scribble")
        if (at(24.7)) guy.react("perk")
        if (at(25.8)) { guy.emote = ""; guy.emote = "heart" }
        if (at(28.0)) guy.react("wave")
        if (at(28.6)) { guy.react("hop"); guy.emote = ""; guy.emote = "heart" }
        if (at(29.2)) guy.react("wave")
        lastT = t
    }
    readonly property var lines: [
        // [from, to, "you" | "claude", text, heard, steps [[at, label]]]
        [2.95, 4.5, "you", "write a beach packing list in notepad", "", []],
        [4.5, 8.3, "claude", "Ooh, a beach list. On it!", "write a beach packing list in notepad", [[5.4, "Opened Notepad"], [7.7, "Typed 14 words"]]],
        [8.65, 9.3, "you", "chrome left, spotify right", "", []],
        [9.3, 11.2, "claude", "Sliding those over.", "chrome left, spotify right", [[10.0, "Google Chrome → left"], [10.35, "Spotify → right"]]],
        [14.45, 16.5, "claude", "Line 2 is missing a colon after the if.", "", []],
        [24.75, 25.75, "you", "remember that my gate is B12", "", []],
        [25.75, 27.3, "claude", "Got it, I'll remember that.", "remember that my gate is B12", [[26.0, "Remembered: my gate is B12"]]]
    ]
    readonly property var line: {
        for (const l of lines) if (t >= l[0] - 0.2 && t < l[1] + 0.2) return l
        return null
    }
    readonly property var clicks: [[13.85, 14.4], [20.75, 21.25]]
    readonly property var click: {
        for (const c of clicks) if (t >= c[0] && t < c[1] + 0.35) return c
        return null
    }
    readonly property var captions: [
        [2.75, 8.3, "Talk. " + heCap + " does it."],
        [8.5, 11.3, "Moves your windows."],
        [11.5, 16.7, "Watch mode flags what you missed."],
        [16.9, 21.7, "A silent study timer."],
        [21.9, 24.5, "Takes notes in meetings."],
        [24.7, 27.3, "Remembers what you tell " + him + "."]
    ]

    // the picture itself; in the tall cut it lies on its side and make_promo.py turns the frames upright
    Item {
        id: scene
        width: 1280
        height: win.tall ? 1600 : 720
        transformOrigin: Item.TopLeft
        rotation: win.tall ? -90 : 0
        y: win.tall ? 1280 : 0
        clip: true

        // ------------------------------------------------------------------ the desktop ---
        Rectangle {
            anchors.fill: parent
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#141B33" }
                GradientStop { position: 1; color: "#271A36" }
            }
        }
        Repeater {
            model: win.tall ? [[100, 420, 400, "#3A4F8A"], [860, 160, 320, "#6B3A6E"], [500, 1000, 460, "#2E5F6B"]]
                            : [[120, 80, 360, "#3A4F8A"], [880, 40, 300, "#6B3A6E"], [520, 380, 420, "#2E5F6B"]]
            Rectangle { required property var modelData; x: modelData[0]; y: modelData[1]; width: modelData[2]; height: width
                        radius: width / 2; color: modelData[3]; opacity: 0.18 }
        }
        Rectangle {      // taskbar
            y: scene.height - 44; width: scene.width; height: 44; color: "#0E1220"; opacity: 0.94
            Row {
                anchors.centerIn: parent; spacing: 12
                Repeater {
                    model: ["#5B8DEF", "#2C3345", "#E8865F", "#2C3345", "#3BA55C", "#2C3345", "#8E6BD8"]
                    Rectangle { required property var modelData; width: 26; height: 26; radius: 7; color: modelData; opacity: 0.85 }
                }
            }
        }

        // beat 2: Notepad, written into
        AppWindow {
            id: pad
            x: 250; y: 150 + win.appsY; width: 600; height: 400; zoom: win.zoom
            title: win.t > 7.7 ? "beach list - Notepad" : "Untitled - Notepad"
            shown: win.easeOut(win.ramp(5.25, 5.45)) * (1 - win.ramp(8.4, 8.65))
            Text {
                x: 22; y: 18; width: parent.width - 44
                font.family: "Consolas"; font.pixelSize: 23; color: "#1E1E1E"; wrapMode: Text.Wrap; lineHeight: 1.15
                text: win.typed(win.note, 5.7, 52) + (win.within(5.4, 8.2) && Math.floor(win.t * 3) % 2 === 0 ? "|" : "")
            }
        }
        Glow { target: pad; a: win.within(5.3, 6.2) ? 1 - win.ramp(5.5, 6.2) : 0 }

        // beat 3: two windows, snapped left and right
        AppWindow {
            id: chrome
            x: win.lerp(230, 0, win.snapL); y: win.lerp(160 + win.appsY, win.deskY, win.snapL)
            width: win.lerp(560, 640, win.snapL); height: win.lerp(360, win.deskH - 44, win.snapL)
            zoom: win.lerp(win.zoom, 1, win.snapL)
            title: "lofi beats - YouTube"
            bar: "#DFE3EA"; body: "#0F0F0F"
            shown: win.easeOut(win.ramp(8.45, 8.65)) * (1 - win.ramp(11.15, 11.4))
            Rectangle { x: 24; y: 22; width: parent.width - 48; height: (parent.width - 48) * 0.5; radius: 10
                gradient: Gradient { GradientStop { position: 0; color: "#3B2E5A" } GradientStop { position: 1; color: "#C0647A" } }
                Text { anchors.centerIn: parent; text: "▶"; font.pixelSize: 54; color: "white"; opacity: 0.9 } }
            Repeater { model: 3; Rectangle { required property int index; x: 24; y: 40 + (chrome.width - 48) * 0.5 + index * 26
                       width: (chrome.width - 48) * (0.8 - index * 0.2); height: 12; radius: 6; color: "#3A3A3A" } }
        }
        AppWindow {
            id: spotify
            x: win.lerp(470, 640, win.snapR); y: win.lerp(250 + win.appsY, win.deskY, win.snapR)
            width: win.lerp(560, 640, win.snapR); height: win.lerp(360, win.deskH - 44, win.snapR)
            zoom: win.lerp(win.zoom, 1, win.snapR)
            title: "Spotify"
            bar: "#121212"; body: "#181818"; ink: "#E0E0E0"
            shown: win.easeOut(win.ramp(8.55, 8.75)) * (1 - win.ramp(11.15, 11.4))
            Row { x: 24; y: 24; spacing: 18
                Rectangle { width: 120; height: 120; radius: 8; color: "#1DB954" }
                Column { spacing: 12; y: 22
                    Rectangle { width: 220; height: 22; radius: 6; color: "#E0E0E0" }
                    Rectangle { width: 150; height: 14; radius: 6; color: "#7A7A7A" } } }
            Repeater { model: 5; Rectangle { required property int index; x: 24; y: 170 + index * 34; width: spotify.width - 48; height: 22; radius: 6
                       color: index === 1 ? "#1F3A2A" : "#232323" } }
        }
        Glow { target: chrome; a: win.within(9.6, 10.6) ? 1 - win.ramp(10.0, 10.6) : 0 }
        Glow { target: spotify; a: win.within(9.95, 10.9) ? 1 - win.ramp(10.35, 10.9) : 0 }

        // beat 4: a code editor, with a mistake in it
        AppWindow {
            id: editor
            x: 200; y: 140 + win.appsY; width: 760; height: 420; zoom: win.zoom
            title: "score.py - Code"
            bar: "#2B2B2B"; body: "#1E1E1E"; ink: "#CCCCCC"
            shown: win.easeOut(win.ramp(11.4, 11.6)) * (1 - win.ramp(16.5, 16.8))
            Column {
                x: 18; y: 24; spacing: 8
                Repeater {
                    model: win.code
                    Row {
                        required property var modelData
                        required property int index
                        spacing: 22
                        readonly property real start: 11.75 + [0, 0.45, 0.95, 1.45][index]
                        Text { text: index + 1; width: 26; horizontalAlignment: Text.AlignRight; font.family: "Consolas"; font.pixelSize: 24; color: "#6E7681" }
                        Text {
                            id: line
                            font.family: "Consolas"; font.pixelSize: 24
                            color: "#D4D4D4"
                            text: win.typed(modelData, parent.start, 40)
                            // the missing colon, flagged once she points it out
                            Rectangle {
                                visible: index === 1 && win.t > 14.9
                                x: line.width + 2; y: line.height - 6; width: 18; height: 5; radius: 2
                                color: "#F07272"; opacity: 0.4 + 0.6 * Math.abs(Math.sin(win.t * 5))
                            }
                        }
                    }
                }
            }
        }

        // beat 5: studying
        AppWindow {
            id: study
            x: 230; y: 150 + win.appsY; width: 660; height: 420; zoom: win.zoom
            title: "Chapter 7 - Cell Biology"
            shown: win.easeOut(win.ramp(16.8, 17.0)) * (1 - win.ramp(21.5, 21.8))
            Text { x: 28; y: 22; text: "7.2  How cells make energy"; font.family: Theme.display; font.pixelSize: 26; font.weight: Font.DemiBold; color: "#222" }
            Repeater { model: 9; Rectangle { required property int index; x: 28; y: 72 + index * 30 + (index > 4 ? 16 : 0); height: 12; radius: 6
                       width: (study.width - 56) * [0.95, 0.9, 0.97, 0.7, 0.4, 0.93, 0.88, 0.96, 0.6][index]
                       color: index === 2 ? "#F7E38A" : "#D8DCE2" } }
        }

        // beat 6: a meeting
        AppWindow {
            id: meeting
            x: 210; y: 140 + win.appsY; width: 700; height: 430; zoom: win.zoom
            title: "Weekly sync - Meeting"
            bar: "#2A2D3A"; body: "#1B1D26"; ink: "#DDE"
            shown: win.easeOut(win.ramp(21.8, 22.0)) * (1 - win.ramp(24.35, 24.6))
            Grid {
                x: 16; y: 16; columns: 2; spacing: 12
                Repeater {
                    model: [["AK", "#5B8DEF"], ["MJ", "#E8865F"], ["SR", "#3BA55C"], ["TL", "#8E6BD8"]]
                    Rectangle {
                        required property var modelData
                        required property int index
                        width: (meeting.width - 44) / 2; height: (meeting.height - 38 - 44) / 2; radius: 10; color: "#2A2D3A"
                        border.width: 3
                        border.color: Math.floor(win.t * 1.6) % 4 === index ? "#5CCFA2" : "transparent"
                        Rectangle { anchors.centerIn: parent; width: 76; height: 76; radius: 38; color: modelData[1]
                            Text { anchors.centerIn: parent; text: modelData[0]; color: "white"; font.family: Theme.display; font.pixelSize: 28; font.bold: true } }
                    }
                }
            }
        }

        // ------------------------------------------------------------------ him (or her) ---
        Item {
            id: stage
            width: guy.width; height: guy.height
            x: win.t < 20 ? win.lerp(win.centreX, win.homeX, win.toHome) : win.lerp(win.homeX, win.centreX, win.toCentre)
            y: win.t < 20 ? win.lerp(win.centreY, win.homeY, win.toHome) : win.lerp(win.homeY, win.centreY, win.toCentre)
            scale: win.t < 20 ? win.lerp(win.bigScale, 1.0, win.toHome)
                              : win.lerp(1.0, win.bigScale, win.toCentre)
            transformOrigin: Item.Bottom
            z: 10
            Mascot {
                id: guy
                s: win.tall ? 230 : 150
                skin: win.skin
                mood: ({ "title": "happy", "idle": "idle", "listening": "listening", "thinking": "thinking", "reply": "excited",
                         "typing": "typing", "done": "happy", "working": "working", "watching": "watching",
                         "spotted": "confused", "timer": "timer", "alarm": "alarm", "love": "love", "notes": "notes",
                         "end": "happy" })[win.phase] || "idle"
                level: win.phase === "listening" ? 0.35 + 0.35 * Math.abs(Math.sin(win.t * 9)) : 0
                talking: win.within(5.0, 5.7) || win.within(9.35, 9.9) || win.within(14.45, 15.4) || win.within(25.8, 26.6)
                lookX: win.phase === "typing" || win.phase === "reply" && win.t < 6 ? -1
                     : win.within(9.6, 9.95) ? -1 : win.within(9.95, 10.4) ? 1 : 0
                lookY: win.phase === "typing" ? -0.3 : 0
                timerEnd: win.within(17.0, 20.6) ? 1 : 0
                timerTotal: 25 * 60000
                timerDone: win.phase === "alarm"
                timerLeftMs: {
                    if (win.t < 17.6) return 25 * 60000
                    if (win.t < 20.0) return Math.max(60000, 25 * 60000 * (1 - win.easeInOut(win.ramp(17.6, 20.0))))
                    return Math.max(0, 59000 * (1 - win.ramp(20.0, 20.6)))
                }
                watchUnread: win.within(13.7, 14.4) ? 1 : 0
                watchBusy: win.within(13.3, 13.7)
            }
        }
        // one-off moves, at their moments

        // ------------------------------------------------------------------ the bubble (the app's look) ---
        Item {
            id: bubble
            z: 11
            readonly property bool on: !!win.line && win.within(win.line[0], win.line[1])
            readonly property bool you: !!win.line && win.line[2] === "you"
            readonly property bool waiting: !!win.line && !bubble.you && win.line[0] === 4.5 && win.t < 5.0
            opacity: on ? 1 : 0
            scale: (on ? 1 : 0.7) * win.zoom
            Behavior on opacity { NumberAnimation { duration: 140 } }
            Behavior on scale { NumberAnimation { duration: 220; easing.type: Easing.OutBack; easing.overshoot: 1.4 } }
            transformOrigin: Item.BottomRight
            width: Math.min(470, body.implicitWidth + 36)
            height: body.implicitHeight + 28
            x: stage.x + guy.width * 0.3 - width
            y: stage.y + guy.height * 0.3 - height - 16
            readonly property color fill: you ? "#22252B" : "#FFF9F4"
            readonly property color edge: you ? "#3A3D44" : "#E8A487"
            Repeater { model: 3
                Rectangle { required property int index; anchors.fill: bg; anchors.margins: -(index + 1) * 3; radius: bg.radius + (index + 1) * 3
                            color: Qt.rgba(0, 0, 0, 0.1 - index * 0.03) } }
            Rectangle { width: 22; height: 22; rotation: 45; color: bubble.fill; border.width: 1.5; border.color: bubble.edge
                        x: bubble.width - 42; y: bubble.height - 13; antialiasing: true }
            Rectangle { id: bg; anchors.fill: parent; radius: 20; color: bubble.fill; border.width: 1.5; border.color: bubble.edge }
            Column {
                id: body
                x: 18; y: 14; spacing: 7
                Text { visible: !!win.line && !bubble.you && win.line[4] !== ""; text: win.line ? "“" + win.line[4] + "”" : ""
                       font.family: Theme.body; font.pixelSize: 16; color: "#8B7C72"; font.italic: true }
                Text {
                    id: said
                    visible: !bubble.waiting
                    width: Math.min(measure.implicitWidth + 2, 430); wrapMode: Text.Wrap
                    font.family: Theme.body; font.pixelSize: 23; font.bold: !bubble.you; font.italic: bubble.you
                    color: bubble.you ? "#F3F1EC" : "#2A1D18"
                    text: !win.line ? "" : bubble.you ? win.typed(win.line[3], win.line[0] + 0.05, 30) || "…"
                                                   : win.typed(win.line[3], win.line[0] === 4.5 ? 5.0 : win.line[0], 42)
                    // the bubble is sized for the whole line up front, like the app's (your words grow as you say them)
                    Text { id: measure; visible: false; font: said.font
                           text: !win.line ? "" : bubble.you ? said.text : win.line[3] }
                }
                Row { visible: bubble.waiting; spacing: 7; height: 26
                    Repeater { model: 3; Rectangle { required property int index; width: 11; height: 11; radius: 6; color: "#E8865F"
                        y: 8 - 6 * Math.max(0, Math.sin(win.t * 9 - index * 0.9)) } } }
                Column { spacing: 4
                    Repeater {
                        model: win.line && !bubble.you ? win.line[5] : []
                        Row { required property var modelData; spacing: 8; visible: win.t >= modelData[0]
                            Text { text: "✓"; color: "#2E9C72"; font.bold: true; font.pixelSize: 17 }
                            Text { text: modelData[1]; color: "#8B7C72"; font.family: Theme.body; font.pixelSize: 17 } }
                    }
                }
            }
        }

        // the talk key, while you hold it
        Rectangle {
            z: 11
            x: 28; y: scene.height - 44 - 66
            width: keyRow.implicitWidth + 30; height: 48; radius: 24; color: "#141824"; border.color: "#2C3345"
            opacity: win.within(2.8, 4.5) || win.within(8.55, 9.3) || win.within(24.65, 25.75) ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 140 } }
            transformOrigin: Item.BottomLeft
            scale: win.tall ? 1.75 : 1.35
            Row { id: keyRow; anchors.centerIn: parent; spacing: 12
                Keycap { text: "Right Alt"; lit: true; anchors.verticalCenter: parent.verticalCenter }
                Text { text: "held"; color: "#C9CDD2"; font.family: Theme.body; font.pixelSize: 19; anchors.verticalCenter: parent.verticalCenter } }
        }

        // the mouse, for the two clicks
        Item {
            id: cursor
            z: 12
            visible: !!win.click
            readonly property real k: win.click ? win.easeInOut(win.ramp(win.click[0], win.click[1] - 0.08)) : 0
            x: win.lerp(scene.width * 0.55, stage.x + guy.width * 0.5, k)
            y: win.lerp(scene.height * 0.78, stage.y + guy.height * 0.55, k)
            scale: (win.click && win.within(win.click[1] - 0.05, win.click[1] + 0.1) ? 0.85 : 1) * win.zoom
            Pixel { unit: 3; color: "#111111"; rows: ["X.......", "XX......", "XXX.....", "XXXX....", "XXXXX...", "XXXXXX..", "XXXXXXX.", "XXXXXXXX",
                                                      "XXXXXX..", "XX.XXX..", "X...XXX.", "....XXX.", ".....XX."] }
            Pixel { unit: 3; x: 3; y: 6; color: "#FFFFFF"; rows: ["X.....", "XX....", "XXX...", "XXXX..", "XXXXX.", "XXX...", "X.XX..", "...X.."] }
        }

        // ------------------------------------------------------------------ captions ---
        Repeater {
            model: win.captions
            Item {
                required property var modelData
                readonly property real a: win.shownFor(modelData[0], modelData[1], 0.3)
                z: 13
                visible: a > 0
                opacity: a
                x: (scene.width - pill.width) / 2
                y: (win.tall ? 96 : 34) + (1 - win.easeOut(win.ramp(modelData[0], modelData[0] + 0.35))) * 16
                Rectangle { id: pill; width: cap.implicitWidth + 52; height: cap.implicitHeight + 26; radius: 22; color: "#E60B0E17"
                            border.color: Qt.rgba(1, 1, 1, 0.08) }
                Text { id: cap; anchors.centerIn: pill; text: modelData[2]; font.family: Theme.display; font.pixelSize: win.tall ? 64 : 46; font.weight: Font.Bold
                       color: "#F3F1EC" }
                Rectangle { anchors.horizontalCenter: pill.horizontalCenter; y: pill.height - 4; width: 56; height: 6; radius: 3; color: "#E8865F" }
            }
        }

        // ------------------------------------------------------------------ title and end ---
        Rectangle {      // the end card's dim
            anchors.fill: parent; z: 9
            color: "#0B0E17"
            opacity: 0.86 * win.easeOut(win.ramp(27.4, 27.9))
        }
        Column {
            z: 13
            anchors.horizontalCenter: parent.horizontalCenter
            y: win.titleY
            spacing: 12
            readonly property real a: win.t < 10 ? 1 - win.ramp(2.0, 2.4) : win.easeOut(win.ramp(27.75, 28.3))
            opacity: a
            visible: a > 0
            Text { anchors.horizontalCenter: parent.horizontalCenter; text: "Claude Hands"; font.family: Theme.display; font.pixelSize: win.tall ? 110 : 72
                   font.weight: Font.Bold; color: "#F3F1EC" }
            Text { anchors.horizontalCenter: parent.horizontalCenter; font.family: Theme.body; font.pixelSize: win.tall ? 44 : 28; color: "#BDB8AF"
                   text: win.t < 10 ? (win.isChar ? "A tiny pixel friend who lives on your screen." : "A tiny Claude who lives on your screen.")
                                    : "Open source · Windows · on your Claude plan" }
            Text { anchors.horizontalCenter: parent.horizontalCenter; visible: win.t > 10; font.family: Theme.mono; font.pixelSize: win.tall ? 36 : 24
                   color: "#E8865F"; text: "github.com/lombarddaniel14-coder/claude-hands" }
        }
    }
}
